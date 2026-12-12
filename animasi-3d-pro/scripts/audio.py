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
# Semua SFX berbasis derau/benturan lembut (tanpa nada sinus murni) supaya tidak terdengar seperti "tit tit" atau dengung.
def _thump(f0, d, v, noise=.0, nlp=30):
    t = tt(d); x = np.sin(2 * np.pi * np.cumsum(f0 * np.exp(-t * 18) + 40) / SR) * np.exp(-t / (d / 4))
    if noise: x = x + lp(rng.standard_normal(len(t)), nlp) * np.exp(-t / (d / 6)) * noise
    return x * v
def _tick(d=.05, k=6, v=1):
    t = tt(d); return lp(rng.standard_normal(len(t)), k) * np.exp(-t * 90) * 1.6 * v
def s_boing(v=1): return _thump(140, .22, .6 * v, .25)          # tolakan kaki
def s_land(v=1): return _thump(110, .26, .9 * v, .7, 40)         # mendarat
def s_pop(v=1): return _tick(.06, 5, .8 * v)                      # klik lembut
def s_bonk(v=1): return _thump(180, .34, .9 * v, .8, 12)         # benturan
def s_whoosh(v=1):
    t = tt(.5); n = rng.standard_normal(len(t)); a = lp(n, 120); b = lp(n, 14); m = np.sin(np.pi * t / .5) ** 2; w = np.clip(t / .5, 0, 1)
    return ((a * (1 - w) + b * w) * m * 3.2) * .6 * v
def s_shock(v=1): return s_whoosh(.5 * v)[:int(.3 * SR)]           # tarikan napas, bukan nada
def s_ding(v=1): return _tick(.08, 3, .6 * v)                     # ketukan kayu
def s_confetti(v=1):
    t = tt(.7); return lp(rng.standard_normal(len(t)), 4) * np.exp(-t * 7) * .5 * v
def s_tembak(v=1):     # letusan: retakan derau + dentuman rendah + gema singkat
    t = tt(.5); n = rng.standard_normal(len(t))
    crack = lp(n, 2.5) * np.exp(-t * 70) * 2.2
    boom = np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 14) + 38) / SR) * np.exp(-t * 12) * 1.3
    tail = lp(n, 40) * np.exp(-t * 9) * .45
    return (crack + boom + tail) * .4 * v
def s_kejut(v=1):      # sengatan jump-scare: ledakan derau + dentuman dalam + desis
    t = tt(1.1); n = rng.standard_normal(len(t))
    hit = (lp(n, 3) * np.exp(-t * 14) * 2.4 + (n - lp(n, 6)) * np.exp(-t * 9) * 1.0)
    boom = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 6) + 30) / SR) * np.exp(-t * 4.5) * 1.6
    return (hit + boom) * .5 * v
def s_guntur(v=1):     # gemuruh jauh: derau rendah yang naik lalu meluruh
    t = tt(3.2); n = rng.standard_normal(len(t)); a = lp(n, 90)
    sw = np.minimum(t / .25, 1) * np.exp(-t / 1.1) * (.6 + .4 * np.abs(np.sin(t * 5.3)))
    return a * sw * 9 * v * .5
def s_derit(v=1):      # kayu berderit: derau disaring sempit yang digeser pelan
    t = tt(.9); n = rng.standard_normal(len(t)); k = (24 + 10 * np.sin(t * 6)).astype(int)
    out = np.zeros(len(t))
    for kk in (14, 22, 33):
        out += (lp(n, kk) - lp(n, kk * 3)) * .9
    return out * np.sin(np.pi * t / .9) ** 1.5 * 5 * v * .35
def ambience(dur, cfg):
    """Alas suara latar tanpa nada: hujan (derau tinggi), angin (derau rendah yang berayun), detak jantung (dua dentuman)."""
    n = int(dur * SR); out = np.zeros(n); g = np.random.default_rng(11); t = np.arange(n) / SR
    k = float(cfg.get('hujan', 0) or 0)
    if k > 0:
        x = g.standard_normal(n); band = lp(x, 3) - lp(x, 60)
        out += band * (.55 + .12 * np.sin(t * .31)) * k * 1.1
    k = float(cfg.get('angin', 0) or 0)
    if k > 0:
        x = lp(g.standard_normal(n), 400); x = x / (np.max(np.abs(x)) or 1)
        out += x * (.35 + .65 * np.abs(np.sin(t * .23 + 1))) * k * 1.4
    k = float(cfg.get('jantung', 0) or 0)
    if k > 0:
        step = .8; i = 0
        while i * step < dur:
            add(out, _thump(70, .22, 1.0, .1, 80), i * step, .9 * k)
            add(out, _thump(60, .2, .8, .1, 80), i * step + .24, .7 * k)
            i += 1
    return out
SFX = {'kejut': s_kejut, 'guntur': s_guntur, 'derit': s_derit, 'tembak': s_tembak, 'jump': s_boing, 'land': s_land, 'pop': s_pop, 'bonk': s_bonk, 'whoosh': s_whoosh, 'shock': s_shock, 'ding': s_ding, 'confetti': s_confetti}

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

def mix(voice, sfx, dur, mood, out, music_db=-17, sfx_db=-8, amb=None):
    # mood 'none'/'off' (bawaan baru) = tanpa musik latar; musik hanya bila story meminta mood fun/calm/epic/spooky.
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
    mu = music(dur, mood) if mood in MOODS else np.zeros(n); mu = mu / (np.max(np.abs(mu)) or 1)
    e = lp(np.abs(v), int(.06 * SR)); e = e / (np.percentile(e[e > 1e-4], 90) if np.any(e > 1e-4) else 1); duck = 1 - .62 * lp(np.clip(e * 2.5, 0, 1), int(.25 * SR))
    m = mu * duck * 10 ** (music_db / 20) * 3
    s = np.zeros(n + SR)
    for ev in sfx:
        f = SFX.get(ev['k'])
        if f: add(s, f(1), ev['t'], ev.get('v', 1))
    s = s[:n] * 10 ** (sfx_db / 20) * 1.2
    vv = v / (np.max(np.abs(v)) or 1) * .8 if np.any(v) else v
    a = ambience(dur, amb) * .18 if amb else 0
    y = vv + m + s + a; y = np.tanh(y * 1.1) / np.tanh(1.1)
    with wave.open(os.fspath(out), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def loudnorm_two_pass(wav_path: str, target: float = -14.0, peak: float = -1.5) -> bool:
    """Normalisasi dua tahap (ukur lalu terapkan) ke -14 LUFS, puncak <= -1.5 dBTP. True bila berhasil.
    Satu tahap loudnorm meleset ~2 LU pada klip pendek/dinamis; dua tahap mendarat di sasaran."""
    import json as _json, re as _re, subprocess as _sp, shutil as _sh, os as _os
    # kompresor ringan dulu: letusan/benturan yang sangat runcing tidak boleh membatasi kenyaringan seluruh klip
    pre = wav_path + ".pre.wav"
    c = _sp.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", wav_path, "-af",
                 "acompressor=threshold=0.12:ratio=5:attack=3:release=90:makeup=2,alimiter=limit=0.9:level=disabled", "-ar", "44100", "-ac", "1", pre], capture_output=True, text=True)
    if c.returncode == 0 and _os.path.exists(pre):
        _sh.move(pre, wav_path)
    p1 = _sp.run(["ffmpeg", "-hide_banner", "-i", wav_path, "-af", f"loudnorm=I={target}:TP={peak}:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
    m = _re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, _re.S)
    if not m:
        return False
    d = _json.loads(m.group(0))
    if d.get("input_i") in ("-inf", None):
        return False
    tmp = wav_path + ".ln.wav"
    af = (f"loudnorm=I={target}:TP={peak}:LRA=11:measured_I={d['input_i']}:measured_TP={d['input_tp']}:measured_LRA={d['input_lra']}"
          f":measured_thresh={d['input_thresh']}:offset={d['target_offset']}:linear=true,alimiter=limit=0.84:level=disabled")
    p2 = _sp.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", wav_path, "-af", af, "-ar", "44100", "-ac", "1", tmp], capture_output=True, text=True)
    if p2.returncode != 0 or not _os.path.exists(tmp):
        return False
    _sh.move(tmp, wav_path)
    return True
