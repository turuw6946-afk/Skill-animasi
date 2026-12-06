#!/usr/bin/env python3
"""Musik latar orisinal + SFX prosedural (bebas lisensi) + ducking di bawah suara -> mix.wav (mono 44.1k).
Dipakai make.py:  mix(voice, sfx_events, duration, mood, out_wav)"""
import numpy as np, wave
import os
SR = 44100
rng = np.random.default_rng(7)
def tt(d): return np.arange(int(d * SR)) / SR
def env_ad(n, a=.005, d=.2):
    t = np.arange(n) / SR; return np.minimum(t / max(a, 1e-4), 1) * np.exp(-t / d)
def lp(x, k):
    """Centered moving-average low-pass in O(n), with edge padding.

    np.convolve on a minute-long voice track and a 60 ms kernel can require
    billions of multiplications; the prefix-sum implementation keeps the mix
    step fast and deterministic.
    """
    x = np.asarray(x)
    if x.size == 0 or k <= 1:
        return x.copy()
    k = int(k)
    left = (k - 1) // 2
    right = k - 1 - left
    padded = np.pad(x.astype(np.float64, copy=False), (left, right), mode='edge')
    prefix = np.empty(padded.size + 1, dtype=np.float64)
    prefix[0] = 0.0
    np.cumsum(padded, dtype=np.float64, out=prefix[1:])
    return ((prefix[k:] - prefix[:-k]) / k).astype(np.result_type(x.dtype, np.float32), copy=False)
def add(buf, x, t, g=1.0):
    i = int(t * SR)
    if i >= len(buf) or i < 0: return
    j = min(len(buf), i + len(x)); buf[i:j] += x[:j - i] * g

# ---------- SFX ----------
def s_boing(v=1):
    t = tt(.32); f = 170 + 330 * (1 - np.exp(-t * 14)); ph = 2 * np.pi * np.cumsum(f * (1 + .06 * np.sin(2 * np.pi * 22 * t))) / SR
    return np.sin(ph) * env_ad(len(t), .004, .12) * .8 * v
def s_land(v=1):
    t = tt(.28); f = 110 * np.exp(-t * 7) + 45; x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14)
    return (x + lp(rng.standard_normal(len(t)), 40) * np.exp(-t * 40) * .7) * .9 * v
def s_pop(v=1):
    t = tt(.16); f = 900 * np.exp(-t * 28) + 260; return np.sin(2 * np.pi * np.cumsum(f) / SR) * env_ad(len(t), .001, .035) * v
def s_bonk(v=1):
    t = tt(.4); f = 260 * np.exp(-t * 9) + 90; x = np.sin(2 * np.pi * np.cumsum(f) / SR) + .4 * np.sign(np.sin(2 * np.pi * np.cumsum(f * 2.01) / SR))
    return (x * np.exp(-t * 11) * .6 + lp(rng.standard_normal(len(t)), 8) * np.exp(-t * 60) * .5) * v
def s_whoosh(v=1):
    t = tt(.5); n = rng.standard_normal(len(t)); a = lp(n, 120); b = lp(n, 14); m = np.sin(np.pi * t / .5) ** 2; w = np.clip(t / .5, 0, 1)
    return ((a * (1 - w) + b * w) * m * 3.2) * .6 * v
def s_shock(v=1):
    t = tt(.55); f = 330 * (1 + .5 * np.clip(t / .3, 0, 1)); x = np.sin(2 * np.pi * np.cumsum(f) / SR) + .5 * np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR)
    return x * env_ad(len(t), .01, .22) * .45 * v
def s_ding(v=1):
    t = tt(1.0); return (np.sin(2 * np.pi * 1318.5 * t) + .5 * np.sin(2 * np.pi * 1975 * t) + .25 * np.sin(2 * np.pi * 2637 * t)) * env_ad(len(t), .002, .35) * .4 * v
def s_confetti(v=1):
    t = tt(.9); x = lp(rng.standard_normal(len(t)), 5) * np.exp(-t * 30) * .9
    for k in range(7): add(x, s_ding(.35)[:int(.4 * SR)] * (1 if k % 2 else .8), .05 + k * .06, 1)
    return x * v
SFX = {'jump': s_boing, 'land': s_land, 'pop': s_pop, 'bonk': s_bonk, 'whoosh': s_whoosh, 'shock': s_shock, 'ding': s_ding, 'confetti': s_confetti}

# ---------- Musik ----------
MOODS = {  # bpm, akor (akar Hz, mayor?), skala semiton arpeggio
    'fun':    dict(bpm=116, ch=[(130.8, 1), (98, 1), (110, 0), (87.3, 1)], kick=1, hat=1, pad=.0),
    'calm':   dict(bpm=88, ch=[(130.8, 1), (110, 0), (87.3, 1), (98, 1)], kick=0, hat=0, pad=.5),
    'epic':   dict(bpm=126, ch=[(110, 0), (87.3, 1), (130.8, 1), (98, 1)], kick=1, hat=1, pad=.4),
    'spooky': dict(bpm=96, ch=[(110, 0), (103.8, 1), (98, 0), (103.8, 1)], kick=0, hat=0, pad=.7)}
def pluck(f, d=.45):
    t = tt(d); return (np.sin(2 * np.pi * f * t) + .35 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 25) + .12 * np.sin(2 * np.pi * f * 9.8 * t) * np.exp(-t * 40)) * env_ad(len(t), .002, d / 3.2)
def bass(f, d=.4):
    t = tt(d); return np.tanh(1.8 * np.sin(2 * np.pi * f * t)) * env_ad(len(t), .004, d / 1.6) * .7
def music(dur, mood='fun'):
    m = MOODS.get(mood, MOODS['fun']); buf = np.zeros(int(dur * SR) + SR); beat = 60 / m['bpm']; bar = 4 * beat
    nb = int(dur / bar) + 1; r = np.random.default_rng(3)
    for b in range(nb):
        root, major = m['ch'][b % 4]; third = 4 if major else 3; tones = [0, third, 7, 12, 12 + third, 19]
        t0 = b * bar
        # bass
        for k, off in enumerate([0, 2, 2.5, 3.5] if m['kick'] else [0, 2]):
            add(buf, bass(root, beat * (1.2 if m['kick'] else 2.2)), t0 + off * beat, .55)
        # pluck arpeggio, 8th notes (bar pertama lebih sepi)
        if b >= 1 or dur < 8:
            for k in range(8):
                if r.random() < (.78 if m['kick'] else .5):
                    n = tones[(k * 2 + b) % len(tones)] if k % 2 == 0 else tones[r.integers(0, len(tones))]
                    add(buf, pluck(root * 4 * 2 ** (n / 12), .5), t0 + k * beat / 2, .17)
        if m['kick']:
            for off in (0, 2):
                x = tt(.25); add(buf, np.sin(2 * np.pi * np.cumsum(110 * np.exp(-x * 22) + 42) / SR) * np.exp(-x * 11), t0 + off * beat, .5)
            for k in range(8):
                x = np.diff(rng.standard_normal(int(.06 * SR)), prepend=0) * np.exp(-tt(.06) * 70)
                add(buf, x, t0 + k * beat / 2 + (beat / 2 if False else 0), .09 if k % 2 else .05)
        if m['pad']:
            x = tt(bar + .6); pad = sum(np.sin(2 * np.pi * root * 2 * 2 ** (n / 12) * x) for n in (0, third, 7)) * np.minimum(x / .5, 1) * np.exp(-np.maximum(x - bar, 0) * 4)
            add(buf, pad, t0, .06 * m['pad'])
    # akhir: akor penutup tepat di ujung
    e = dur - 1.1; buf[int(e * SR):] *= 0
    root = m['ch'][0][0]
    for n in (0, 4, 7, 12, 16):
        add(buf, pluck(root * 4 * 2 ** (n / 12), 1.6), e, .16);
    add(buf, bass(root, 1.6), e, .6)
    buf[:int(dur * SR)] *= np.minimum(np.arange(int(dur * SR)) / SR / .4, 1)  # fade-in
    return buf[:int(dur * SR)]

def mix(voice, sfx, dur, mood, out, music_db=-17, sfx_db=-8):
    """Render a repeatable mono mix; reject invalid durations before allocating buffers."""
    if not np.isfinite(dur) or dur <= 0:
        raise ValueError("dur harus berupa angka positif dan terbatas")
    # SFX use noise for texture. Reset their generator per render so identical
    # story inputs produce byte-identical audio regardless of prior calls.
    global rng
    rng = np.random.default_rng(7)
    n = int(dur * SR)
    if n < 1:
        raise ValueError("dur terlalu pendek untuk menghasilkan sampel audio")
    v = np.zeros(n); v[:min(n, len(voice))] = voice[:n]
    mu = music(dur, mood); mu = mu / (np.max(np.abs(mu)) or 1)
    e = lp(np.abs(v), int(.06 * SR)); e = e / (np.percentile(e[e > 1e-4], 90) if np.any(e > 1e-4) else 1); duck = 1 - .62 * lp(np.clip(e * 2.5, 0, 1), int(.25 * SR))
    m = mu * duck * 10 ** (music_db / 20) * 3
    s = np.zeros(n + SR)
    for ev in sfx:
        f = SFX.get(ev['k'])
        if f: add(s, f(1), ev['t'], ev.get('v', 1))
    s = s[:n] * 10 ** (sfx_db / 20) * 1.2
    vv = v / (np.max(np.abs(v)) or 1) * .8 if np.any(v) else v
    y = vv + m + s; y = np.tanh(y * 1.1) / np.tanh(1.1)
    with wave.open(os.fspath(out), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
