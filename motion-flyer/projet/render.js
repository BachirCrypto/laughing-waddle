// Deterministic frame-by-frame renderer: seeks the GSAP timeline, screenshots,
// pipes frames to ffmpeg. Usage:
//   node render.js preview out_dir t1 t2 ...      -> PNG stills
//   node render.js video out.mp4 [subframes] [fps] -> MP4 (temporal supersampling = motion blur)
const { chromium } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path');
const { spawn } = require('child_process');

const ROOT = __dirname;
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg' };
const server = http.createServer((req, res) => {
  const f = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
});

(async () => {
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;
  const browser = await chromium.launch({ args: ['--disable-gpu-vsync', '--disable-frame-rate-limit'] });
  const page = await browser.newPage({ viewport: { width: 1080, height: 1312 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.error('PAGE ERROR', e.message));
  page.on('console', m => { if (m.type() === 'error') console.error('console:', m.text()); });
  await page.goto(`http://127.0.0.1:${port}/index.html`);
  await page.waitForFunction(() => window.READY === true, null, { timeout: 20000 });
  const duration = await page.evaluate(() => window.DURATION);
  fs.writeFileSync(path.join(ROOT, 'sfx.json'), JSON.stringify(await page.evaluate(() => ({ duration: window.DURATION, cues: window.SFX })), null, 1));
  const mode = process.argv[2];
  const view = await page.$('#view');
  const shot = (type = 'png') => view.screenshot({ type, ...(type === 'jpeg' ? { quality: 96 } : {}) });

  if (mode === 'preview') {
    const out = process.argv[3]; fs.mkdirSync(out, { recursive: true });
    const times = process.argv.slice(4).map(Number).sort((a, b) => a - b);
    // render forward from 0 so every tween initialises in order
    let t = 0;
    for (const target of times) {
      while (t < target - 0.25) { await page.evaluate(x => window.renderFrame(x), t); t += 0.25; }
      await page.evaluate(x => window.renderFrame(x), target); t = target;
      fs.writeFileSync(path.join(out, `t${target.toFixed(2).padStart(6, '0')}.png`), await shot());
    }
    console.log('duration', duration);
  } else {
    // node render.js video out.mp4 SUB FPS [startFrame endFrame]
    const out = process.argv[3];
    const SUB = +(process.argv[4] || 4), FPS = +(process.argv[5] || 30);
    const N = Math.ceil(duration * FPS);
    const F0 = +(process.argv[6] || 0), F1 = Math.min(N, +(process.argv[7] || N));
    // pre-roll so every tween initialises in timeline order
    for (let t = 0; t < F0 / FPS - 0.3; t += 0.25) await page.evaluate(x => window.renderFrame(x), t);
    const tmp = out + '.part.mp4';
    const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS * SUB), '-i', '-',
      '-vf', `tmix=frames=${SUB},select='eq(mod(n\\,${SUB})\\,${SUB - 1})',setpts=N/${FPS}/TB,format=yuv420p`, '-r', String(FPS),
      '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-profile:v', 'high', '-movflags', '+faststart', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
    const t0 = Date.now();
    // shutter 180°: sub-samples spread over half a frame interval, centred on the frame time
    for (let i = F0; i < F1; i++) {
      for (let s = 0; s < SUB; s++) {
        const t = Math.max(0, i / FPS + (s / SUB - 0.5) * (0.5 / FPS));
        await page.evaluate(x => window.renderFrame(x), t);
        const buf = await shot('jpeg');
        if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      }
      if (i % 30 === 0) console.log(`frame ${i}/${N}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end();
    const code = await new Promise(r => ff.on('close', r));
    if (code === 0) fs.renameSync(tmp, out);
    console.log(code === 0 ? 'done' : 'FFMPEG FAILED', out, ((Date.now() - t0) / 1000).toFixed(0) + 's');
  }
  await browser.close(); server.close();
})();
