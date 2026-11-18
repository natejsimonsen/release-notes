// Check a built tour page in real Chrome: the bed starts at 0:00 and click ticks fire on time.
// Usage: node test_player.mjs <index.html> [--locked] [--seconds N]
//   --locked uses Chrome's real autoplay block (audio waits for a gesture): expect the "Click anywhere for sound"
//   pill, then sound after one click on the video, and the video must keep playing.
// Prints JSON: page errors, audio starts (dur ~tour length = bed, ~0.1 s = click) with times, pill state.
import path from 'node:path';
import { chromium } from 'playwright-core';

const file = path.resolve(process.argv[2]);
const locked = process.argv.includes('--locked');
const si = process.argv.indexOf('--seconds');
const secs = si > 0 ? +process.argv[si + 1] : 20;
// Headless Chrome's default policy blocks audio until a gesture, like a cold page load; the flag allows it,
// like a reader who already clicked around the host app.
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: locked ? [] : ['--autoplay-policy=no-user-gesture-required'] });
try {
  const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
  const errs = [];
  page.on('pageerror', (e) => errs.push(String(e)));
  await page.addInitScript(() => {
    window.__starts = [];
    const o = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...a) { window.__starts.push({ at: performance.now(), dur: this.buffer ? this.buffer.duration : 0 }); return o.apply(this, a); };
  });
  await page.goto('file://' + file);
  await page.waitForTimeout(3000);
  const state = () => page.evaluate(() => ({
    pill: !document.querySelector('#snd').classList.contains('off'),
    paused: document.querySelector('#v').paused,
    time: document.querySelector('#time').textContent,
    starts: window.__starts.map((s) => ({ t: +((s.at - (window.__starts[0] || s).at) / 1000).toFixed(2), dur: +s.dur.toFixed(2) })),
  }));
  const before = await state();
  if (locked) await page.mouse.click(700, 450);
  await page.waitForTimeout(secs * 1000);
  console.log(JSON.stringify({ errs, before: locked ? before : undefined, after: await state() }));
} finally {
  await browser.close();
}
