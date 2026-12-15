// Render WebGL2 frames in headless Chromium and stream them directly to FFmpeg.
// Usage: node scripts/render.mjs timeline.json --events sfx.json
//        node scripts/render.mjs timeline.json --audio mix.wav --out final.mp4 --ass captions.ass [--clean clean.mp4]
//        node scripts/render.mjs --doctor
import fs from 'node:fs';
import path from 'node:path';
import {spawn, spawnSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';

const here = path.dirname(fileURLToPath(import.meta.url));
const enginePath = path.join(here, 'engine.html');
const argv = process.argv.slice(2);
const has = (name) => argv.includes(`--${name}`);
const option = (name, fallback = undefined) => {
  const index = argv.indexOf(`--${name}`);
  if (index < 0) return fallback;
  const next = argv[index + 1];
  return !next || next.startsWith('--') ? true : next;
};

async function loadPlaywright() {
  const require = createRequire(import.meta.url);
  for (const candidate of ['playwright', 'playwright-core', '/opt/npm-tools/node_modules/playwright']) {
    try {
      return require(candidate);
    } catch {}
    try {
      return await import(candidate.startsWith('/') ? pathToFileURL(path.join(candidate, 'index.mjs')).href : candidate);
    } catch {}
  }
  throw new Error('Paket Playwright tidak ditemukan. Jalankan npm install di folder skill.');
}

function findSystemBrowser() {
  if (process.env.CHROME_PATH && fs.existsSync(process.env.CHROME_PATH)) return process.env.CHROME_PATH;
  const candidates = process.platform === 'win32'
    ? ['chrome.exe', 'msedge.exe', 'chromium.exe']
    : process.platform === 'darwin'
      ? ['google-chrome', 'chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium']
      : ['chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable', 'chrome'];
  const locator = process.platform === 'win32' ? 'where.exe' : 'which';
  for (const candidate of candidates) {
    const found = spawnSync(locator, [candidate], {encoding: 'utf8', windowsHide: true});
    if (found.status === 0 && found.stdout.trim()) {
      const resolved = found.stdout.trim().split(/\r?\n/)[0];
      if (fs.existsSync(resolved)) return resolved;
    }
  }
  return undefined;
}

function launchOptions() {
  const software = process.env.GPU !== '1';
  const args = ['--ignore-gpu-blocklist', '--disable-dev-shm-usage'];
  if (software) args.push('--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader');
  else args.push('--enable-gpu-rasterization');
  const options = {args};
  const browserPath = findSystemBrowser();
  if (browserPath) options.executablePath = browserPath;
  return options;
}

async function openBrowser() {
  const playwright = await loadPlaywright();
  const chromium = playwright.chromium ?? playwright.default?.chromium;
  if (!chromium) throw new Error('Playwright tidak menyediakan Chromium. Pasang ulang paket Playwright.');
  try {
    return await chromium.launch(launchOptions());
  } catch (error) {
    const hint = process.env.CHROME_PATH
      ? ` Periksa CHROME_PATH=${process.env.CHROME_PATH} dan dependensi sistem Chromium.`
      : ' Jalankan `npx playwright install chromium`, atau set CHROME_PATH ke browser sistem.';
    throw new Error(`Chromium gagal dijalankan.${hint} Detail: ${error.message}`);
  }
}

async function doctor() {
  const browser = await openBrowser();
  try {
    const page = await browser.newPage({viewport: {width: 320, height: 240}});
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.goto(pathToFileURL(enginePath).href);
    const available = await page.evaluate(() => Boolean(document.querySelector('canvas')?.getContext('webgl2')));
    if (!available) throw new Error('Browser ini tidak menyediakan WebGL2. Coba Chromium lain atau set GPU=1.');
    const smoke = {fps: 24, w: 128, h: 128, env: 'day', cast: {}, props: {}, events: [], speech: [], duration: 1};
    await page.evaluate((spec) => boot(spec), smoke);
    await page.evaluate(() => renderFrame());
    if (errors.length) throw new Error(`Kesalahan engine: ${errors.join('; ')}`);
    console.log('Chromium, WebGL2, dan engine animasi siap.');
  } finally {
    await browser.close();
  }
}

function parseTimeline(specPath) {
  if (!specPath || specPath.startsWith('--')) throw new Error('Berkas timeline.json harus diberikan sebagai argumen pertama.');
  const data = JSON.parse(fs.readFileSync(specPath, 'utf8'));
  if (!Number.isFinite(data.fps) || data.fps <= 0 || !Number.isFinite(data.duration) || data.duration <= 0) {
    throw new Error('timeline.json harus memiliki fps dan duration positif.');
  }
  if (!Number.isInteger(data.w) || !Number.isInteger(data.h) || data.w < 64 || data.h < 64) {
    throw new Error('timeline.json harus memiliki lebar/tinggi canvas minimal 64 piksel.');
  }
  return data;
}

function escapeFilterPath(filename) {
  let escaped = path.resolve(filename).replaceAll('\\', '/');
  for (const character of ['\\', "'", ':', ',', '[', ']']) escaped = escaped.replaceAll(character, `\\${character}`);
  return `'${escaped}'`;
}

function defaultFontDirectory() {
  const candidates = process.platform === 'win32'
    ? [path.join(process.env.WINDIR || 'C:/Windows', 'Fonts')]
    : process.platform === 'darwin'
      ? ['/System/Library/Fonts', '/Library/Fonts']
      : ['/usr/share/fonts', '/usr/local/share/fonts'];
  return candidates.find((candidate) => fs.existsSync(candidate));
}

function subtitleFilter(assFile) {
  const fontDirectory = option('fontsdir', defaultFontDirectory());
  return `ass=filename=${escapeFilterPath(assFile)}${fontDirectory ? `:fontsdir=${escapeFilterPath(fontDirectory)}` : ''}`;
}

function encoderOptions(fps, crf, preset) {
  return [
    '-c:v', 'libx264', '-preset', String(preset), '-crf', String(crf),
    '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-r', String(fps), '-movflags', '+faststart',
  ];
}

function audioOptions() {
  return ['-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-af', process.env.REBOX_AUDIO_DONE ? 'alimiter=limit=0.84:level=disabled' : 'loudnorm=I=-14:TP=-1.5:LRA=9'];
}

let LOOK_VF = process.env.REBOX_LOOK_VF || '';
const withLook = (chain) => (LOOK_VF ? `${LOOK_VF},${chain}` : chain);

function pushOutput(args, videoMap, audio, fps, crf, preset, filename) {
  args.push('-map', videoMap);
  if (audio) args.push('-map', '1:a:0');
  args.push(...encoderOptions(fps, crf, preset));
  if (audio) args.push(...audioOptions());
  else args.push('-an');
  args.push('-shortest', filename);
}

async function render(specPath) {
  const spec = parseTimeline(specPath);
  // Supersampling (VIP): render lebih besar, lalu perkecil halus (lanczos) + penajaman ringan agar tepi bersih dan tajam.
  if (Number(spec.ss) > 1 && !option('stills') && !option('events')) {
    const ss = Math.min(Number(spec.ss), 2);
    const outW = spec.w, outH = spec.h;
    spec.w = Math.round(outW * ss / 2) * 2;
    spec.h = Math.round(outH * ss / 2) * 2;
    const down = `scale=${outW}:${outH}:flags=lanczos,unsharp=5:5:0.45:5:5:0.0`;
    LOOK_VF = LOOK_VF ? `${down},${LOOK_VF}` : down;
  }
  const browser = await openBrowser();
  const page = await browser.newPage({viewport: {width: 320, height: 240}});
  const pageErrors = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));
  let ffmpeg;
  let ffmpegDone;
  try {
    await page.goto(pathToFileURL(enginePath).href);
    await page.evaluate((timeline) => boot(timeline), spec);
    const frameCount = Math.round(spec.duration * spec.fps);
    const eventsFile = option('events');
    if (eventsFile) {
      await page.evaluate((count) => {
        for (let frame = 0; frame < count; frame++) simFrame(frame);
      }, frameCount);
      fs.writeFileSync(eventsFile, JSON.stringify(await page.evaluate(() => getSfx()), null, 2));
      console.log(`Event SFX disimpan: ${eventsFile}`);
      return;
    }

    const stillsOpt = option('stills');
    if (stillsOpt) {
      const wanted = stillsOpt.split(',').map((x) => Math.round(Number(x))).filter((x) => Number.isFinite(x) && x >= 0);
      const dir = option('still-dir', '.');
      fs.mkdirSync(dir, {recursive: true});
      const last = Math.min(frameCount - 1, Math.max(...wanted));
      for (let frame = 0; frame <= last; frame++) {
        const hit = wanted.includes(frame);
        const base64 = await page.evaluate(([index, shoot]) => { simFrame(index); if (!shoot) return ''; renderFrame(); return png(0.95); }, [frame, hit]);
        if (hit) fs.writeFileSync(path.join(dir, `f_${frame}.jpg`), Buffer.from(base64, 'base64'));
      }
      console.log(`Frame uji disimpan di: ${dir}`);
      return;
    }

    const output = option('out', 'out.mp4');
    const audio = option('audio');
    const ass = option('ass');
    const clean = option('clean');
    const crf = Number(option('crf', '18'));
    const preset = option('preset', 'veryfast');
    if (!Number.isInteger(crf) || crf < 0 || crf > 51) throw new Error('--crf harus berupa bilangan bulat 0-51.');
    if (audio && !fs.existsSync(audio)) throw new Error(`Berkas audio tidak ditemukan: ${audio}`);
    if (ass && !fs.existsSync(ass)) throw new Error(`Berkas subtitle ASS tidak ditemukan: ${ass}`);
    if (clean && path.resolve(clean) === path.resolve(output)) throw new Error('--clean dan --out harus menunjuk ke berkas yang berbeda.');

    const args = [
      '-y', '-hide_banner', '-loglevel', 'error',
      '-f', 'image2pipe', '-framerate', String(spec.fps), '-c:v', 'mjpeg', '-i', '-',
    ];
    if (audio) args.push('-i', audio);
    const videoEncoder = encoderOptions(spec.fps, crf, preset);
    const soundEncoder = audio ? audioOptions() : ['-an'];

    if (ass && clean) {
      const subtitles = subtitleFilter(ass);
      args.push('-filter_complex', `[0:v]${LOOK_VF ? LOOK_VF + ',' : ''}split=2[captioned_in][plain];[captioned_in]${subtitles}[captioned]`);
      pushOutput(args, '[captioned]', audio, spec.fps, crf, preset, output);
      pushOutput(args, '[plain]', audio, spec.fps, crf, preset, clean);
    } else if (ass) {
      args.push('-vf', withLook(subtitleFilter(ass)));
      args.push('-map', '0:v:0');
      if (audio) args.push('-map', '1:a:0');
      args.push(...videoEncoder, ...soundEncoder, '-shortest', output);
    } else {
      if (LOOK_VF) args.push('-vf', LOOK_VF);
      args.push('-map', '0:v:0');
      if (audio) args.push('-map', '1:a:0');
      args.push(...videoEncoder, ...soundEncoder, '-shortest', output);
    }

    ffmpeg = spawn('ffmpeg', args, {stdio: ['pipe', 'inherit', 'inherit'], windowsHide: true});
    ffmpegDone = new Promise((resolve, reject) => {
      ffmpeg.once('error', reject);
      ffmpeg.once('close', (code) => resolve(code));
    });
    const framesStartedAt = Date.now();
    for (let frame = 0; frame < frameCount; frame++) {
      if (pageErrors.length) throw new Error(`Engine JavaScript gagal: ${pageErrors.join('; ')}`);
      const blur = Number.isInteger(spec.blur) && spec.blur > 1 ? spec.blur : 0;
      const base64 = blur
        ? await page.evaluate(([index, samples]) => simBlur(index, samples), [frame, blur])
        : await page.evaluate((index) => {
          simFrame(index);
          renderFrame();
          return png(0.97);
        }, frame);
      const buffer = Buffer.from(base64, 'base64');
      if (!ffmpeg.stdin.write(buffer)) {
        await new Promise((resolve, reject) => {
          ffmpeg.stdin.once('drain', resolve);
          ffmpeg.stdin.once('error', reject);
        });
      }
      if (frame % 60 === 0) {
        const elapsed = ((Date.now() - framesStartedAt) / 1000).toFixed(0);
        console.error(`frame ${frame + 1}/${frameCount} | ${elapsed}s`);
      }
    }
    ffmpeg.stdin.end();
    const code = await ffmpegDone;
    if (code !== 0) throw new Error(`FFmpeg berhenti dengan kode ${code}. Periksa error FFmpeg di atas.`);
    if (!fs.existsSync(output) || fs.statSync(output).size === 0) throw new Error(`FFmpeg tidak membuat berkas: ${output}`);
    if (clean && (!fs.existsSync(clean) || fs.statSync(clean).size === 0)) throw new Error(`Versi tanpa teks tidak terbuat: ${clean}`);
    console.log(`Render selesai: ${output}${clean ? ` | ${clean}` : ''}`);
  } catch (error) {
    if (ffmpeg && ffmpeg.exitCode === null) ffmpeg.kill('SIGTERM');
    if (ffmpegDone) await ffmpegDone.catch(() => {});
    throw error;
  } finally {
    await browser.close();
  }
}

async function main() {
  if (has('doctor')) {
    await doctor();
    return;
  }
  const timelinePath = argv.find((argument) => !argument.startsWith('--'));
  await render(timelinePath);
}

main().catch((error) => {
  console.error(`Render gagal: ${error.message}`);
  process.exitCode = 1;
});
