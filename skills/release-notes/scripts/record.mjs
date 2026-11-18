// Screen-record feature clips for a release-notes tour, headless, with a drawn cursor and click rings.
//
// Usage:  node record.mjs <clips.mjs> [clipName ...]
//   clips.mjs exports `default` = { base, width, height, scale, cookies, clips: { name: async (r) => { ... } } }
//   Each clip function gets the recorder `r` (see the API below) and must call r.begin(name) ... r.end(name).
//   Output per clip: <name>.mp4 (30 fps, H.264, faststart) and <name>.marks.json (caption cue times).
//
// Why CDP screencast and not recordVideo: screencast frames carry real timestamps, so pauses can be cut
// out (r.cut()/r.resume()) without jumps, and the capture can run at 4K via the device scale factor.
import fs from 'node:fs';
import path from 'node:path';
import { execSync } from 'node:child_process';
import { chromium } from 'playwright-core';

const [, , cfgPath, ...only] = process.argv;
const cfg = (await import(path.resolve(cfgPath))).default;
const W = cfg.width ?? 1280, H = cfg.height ?? 800, DSF = cfg.scale ?? 3;
const OUT = cfg.outDir ?? path.join(path.dirname(path.resolve(cfgPath)), 'clips');
fs.mkdirSync(OUT, { recursive: true });

// The cursor is drawn by the page itself (headless Chrome has none). The click ring is the visual
// cue viewers follow, and later find_clicks.py detects it to place the click sounds.
const RING = cfg.ringColor ?? '#3ddc84';
const CURSOR = (ring) => {
  const mk = () => {
    if (document.getElementById('__cur') || !document.body) return;
    const c = document.createElement('div'); c.id = '__cur';
    c.innerHTML = '<svg width="24" height="24" viewBox="0 0 24 24"><path d="M4 2l16 9-7 2-3 7z" fill="#fff" stroke="#000" stroke-width="1.5"/></svg>';
    const p = window.__mp || [innerWidth / 2, innerHeight / 2];
    c.style.cssText = `position:fixed;z-index:2147483647;pointer-events:none;left:${p[0]}px;top:${p[1]}px;filter:drop-shadow(0 2px 4px rgba(0,0,0,.6))`;
    document.body.appendChild(c);
    addEventListener('mousemove', (e) => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
    addEventListener('mousedown', (e) => {
      const r = document.createElement('div');
      r.style.cssText = `position:fixed;z-index:2147483646;pointer-events:none;left:${e.clientX - 18}px;top:${e.clientY - 18}px;width:36px;height:36px;border-radius:50%;border:3px solid ${ring};transition:all .45s;opacity:1`;
      document.body.appendChild(r);
      requestAnimationFrame(() => { r.style.transform = 'scale(1.8)'; r.style.opacity = 0; });
      setTimeout(() => r.remove(), 500);
    }, true);
  };
  mk(); document.addEventListener('DOMContentLoaded', mk); setInterval(mk, 200);
};

// A real window size + device scale factor gives true 4K frames with nothing cropped (viewport: null).
const browser = await chromium.launch({
  channel: cfg.channel, executablePath: cfg.executablePath, headless: true,
  args: [`--force-device-scale-factor=${DSF}`, `--window-size=${W},${H + 87}`],
});
try {
  const ctx = await browser.newContext({ viewport: null, colorScheme: cfg.colorScheme ?? 'dark' });
  if (cfg.cookies) await ctx.addCookies(typeof cfg.cookies === 'function' ? await cfg.cookies() : cfg.cookies);
  await ctx.addInitScript(CURSOR, RING);
  const page = await ctx.newPage();
  const cdp = await ctx.newCDPSession(page);
  let frames = null, dir = '', paused = false, resumed = false, skew = 0, lastT = 0, marks = {};
  cdp.on('Page.screencastFrame', (f) => {
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
    if (!frames || paused) return;
    let t = f.metadata.timestamp - skew;
    if (resumed) { skew += t - lastT - 0.04; t = lastT + 0.04; resumed = false; } // close the gap a cut left
    const file = `${dir}/${String(frames.length).padStart(5, '0')}.jpg`;
    fs.writeFileSync(file, Buffer.from(f.data, 'base64')); frames.push({ file, t }); lastT = t;
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, everyNthFrame: 1, maxWidth: W * DSF, maxHeight: H * DSF });

  const wait = (ms) => page.waitForTimeout(ms);
  let mx = W / 2, my = H / 2;
  // Eased mouse glide: reads as a person moving the mouse, not a teleport.
  async function glide(x, y, ms = 700) {
    const n = Math.max(8, Math.round(ms / 22)), x0 = mx, y0 = my;
    for (let k = 1; k <= n; k++) {
      const p = k / n, e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
      await page.mouse.move(x0 + (x - x0) * e, y0 + (y - y0) * e); await wait(14);
    }
    mx = x; my = y;
  }
  const L = (t) => (typeof t === 'string' ? page.getByLabel(t, { exact: true }).first() : t);
  async function at(target, dx = 0, dy = 0) {
    const loc = L(target); await loc.scrollIntoViewIfNeeded(); const b = await loc.boundingBox();
    return [b.x + b.width / 2 + dx, b.y + b.height / 2 + dy];
  }
  const r = {
    page, wait, glide,
    base: cfg.base ?? '',
    /** Glide to a locator (or aria-label string), pause, click (down, 70 ms, up). */
    async to(target, { click = true, dx = 0, dy = 0, pause = 300, ms = 650 } = {}) {
      const [x, y] = await at(target, dx, dy); await glide(x, y, ms); await wait(pause);
      if (click) { await page.mouse.down(); await wait(70); await page.mouse.up(); }
    },
    async type(text, delay = 55) { await page.keyboard.type(text, { delay }); },
    async scroll(total, ms = 1500) { const n = Math.round(ms / 22); for (let k = 0; k < n; k++) { await page.mouse.wheel(0, total / n); await wait(14); } },
    /** Put the cursor somewhere without filming the move. */
    async park(x, y) { await page.mouse.move(x, y); mx = x; my = y; await page.evaluate((p) => { window.__mp = p; }, [x, y]); },
    async near(target, dx = -90, dy = 40) { const [x, y] = await at(target); await r.park(x + dx, y + dy); await wait(250); },
    async open(p, ms = 4000) { await page.goto(r.base + p, { waitUntil: 'domcontentloaded' }); await wait(ms); await r.park(W / 2, H / 2); },
    neutral: () => glide(W * 0.62, H * 0.78, 600),
    begin(name) { dir = path.join(OUT, `frames-${name}`); fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir); frames = []; paused = false; resumed = false; skew = 0; marks = {}; },
    /** Stop filming (page loads, slow saves); resume() continues with no visible jump. */
    cut() { paused = true; },
    resume() { paused = false; resumed = true; },
    /** Remember "now" as a caption cue, e.g. r.mark('settings'). */
    mark(k) { marks[k] = +(lastT - frames[0].t).toFixed(2); },
    end(name, tail = 0.35) {
      const fr = frames; frames = null;
      const tEnd = fr[fr.length - 1].t + tail;
      const list = fr.map((f, i) => `file '${path.basename(f.file)}'\nduration ${Math.max(0.02, (fr[i + 1] ? fr[i + 1].t : tEnd) - f.t).toFixed(3)}`).join('\n') + `\nfile '${path.basename(fr[fr.length - 1].file)}'\n`;
      fs.writeFileSync(`${dir}/list.txt`, list);
      const mp4 = path.join(OUT, `${name}.mp4`);
      execSync(`ffmpeg -y -loglevel error -f concat -safe 0 -i "${dir}/list.txt" -vf "fps=30,scale=${W * DSF}:${H * DSF}:flags=lanczos" -c:v libx264 -preset medium -crf 27 -pix_fmt yuv420p -movflags +faststart "${mp4}"`);
      fs.writeFileSync(path.join(OUT, `${name}.marks.json`), JSON.stringify(marks));
      console.log(name, fr.length, 'frames', (tEnd - fr[0].t).toFixed(1) + 's', (fs.statSync(mp4).size / 1024 | 0) + 'KB', JSON.stringify(marks));
    },
  };
  for (const [name, fn] of Object.entries(cfg.clips)) {
    if (only.length && !only.includes(name)) continue;
    await fn(r);
  }
} finally {
  await browser.close();
}
