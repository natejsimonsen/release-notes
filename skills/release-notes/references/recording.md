# Recording clips

`node scripts/record.mjs <clips.mjs> [name ...]` records each clip function into `clips/<name>.mp4`
(30 fps H.264, faststart) and `clips/<name>.marks.json`. Install `playwright-core` next to the clips
file (`npm i playwright-core`) and run node from there, or copy `record.mjs` beside it.

## clips.mjs

```js
export default {
  base: 'https://app.example.com', width: 1280, height: 800, scale: 3, // 3840x2400 frames, nothing cropped
  channel: 'chrome',               // or executablePath; bundled Chromium works too (no media needed here)
  colorScheme: 'dark',
  cookies: [{ name: 'session', value: process.env.APP_SESSION, domain: 'app.example.com', path: '/', secure: true, httpOnly: true }],
  clips: {
    async star(r) {
      await r.open('/docs/demo-folder');                          // navigate, wait, park cursor (not filmed)
      const row = r.page.locator('tr', { hasText: 'Demo doc' }).first();
      await r.near(row.getByRole('link'), 260, 40);               // start the cursor near the action
      r.begin('star'); await r.wait(400);
      await r.to(row.getByRole('button', { name: /^star/i }));    // glide, pause, click (ring shows)
      r.mark('table');
      await r.to(r.page.getByRole('link', { name: 'Demo doc' })); r.cut(); await r.wait(2500); r.resume(); // hide the load
      await r.to('Star document'); r.mark('doc');
      await r.neutral(); await r.wait(900);
      r.end('star');
    },
  },
};
```

API on `r`: `open(path, ms)`, `to(locatorOrAriaLabel, {click, dx, dy, pause, ms})`, `glide(x, y, ms)`,
`type(text, delayMs)`, `scroll(px, ms)`, `park(x, y)`, `near(target, dx, dy)`, `neutral()`, `wait(ms)`,
`begin(name)`, `cut()`, `resume()`, `mark(key)`, `end(name)`, plus `r.page` for anything else.

## Why it works this way

- CDP `Page.startScreencast` frames carry timestamps, so `cut()`/`resume()` remove waits with no jump and
  ffmpeg's concat demuxer replays the real timing. `recordVideo` can do neither.
- `--force-device-scale-factor` + `--window-size` + `viewport: null` gives true 4K with nothing cropped.
- Headless Chrome has no cursor, so an init script draws one and a #3ddc84 ring on every mousedown.
  Viewers follow the ring, and `find_clicks.py` uses it to place click sounds. Keep the color unique
  in your UI or change `ringColor` and the detector thresholds together.
- Auth for SSO-protected apps: put the access cookie in `cookies` (for Cloudflare Access:
  `cloudflared access token -app=<url>` as `CF_Authorization`). If the token is missing, log in first.

## Clip rules owners asked for

- Simple: "a browser animating what changed". One idea per clip, 8-18 s, start mid-context, end on the
  result. No intro cards, no play buttons, no text where the UI already says it.
- Before/after first when a familiar feature changed (toggle the setting for the "before" take, restore it).
- Fast pacing: cut every load, keep ~300 ms pauses before clicks, ~0.9 s on the result. Owners asked for
  "10% faster", then "25% faster": build pacing as constants so this is one change.
- Captions: big and bold on the video, one short sentence each, timed from `marks.json`.
- Show the whole flow the caption promises (e.g. star it, then find it in the Starred list).
- Stop and ask before clicks that change shared state (applying a theme, deleting, sending a notification).

## Review

Contact sheet per clip (`fps=2,tile=5x6`), crops around each click, and a frame at each caption cue.
Encode for embedding at `-preset medium -crf 27`; six 4K clips came to ~7 MB.
