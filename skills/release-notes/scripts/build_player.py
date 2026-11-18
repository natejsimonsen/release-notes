"""Build the self-contained tour page: player template + clips + (optional) music bed and click ticks.

Usage:
  python build_player.py <tour.json> <out.html> [--music music.mp3 --click click.wav --bed bed.py]

tour.json holds the page text, chapters (clip path, captions, URL bar, clicks) and the "also new" list;
see tour.example.json. Clip paths are relative to tour.json. Without --music the page is silent.
"""
import base64, html, json, os, re, subprocess, sys

args = sys.argv[1:]
tour_path, out = args[0], args[1]
opt = {args[k]: args[k + 1] for k in range(2, len(args) - 1, 2)}
tour = json.load(open(tour_path))
base = os.path.dirname(os.path.abspath(tour_path))
s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'player', 'template.html')).read()


def dur(path):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                                capture_output=True, text=True, check=True).stdout)


chapters = tour['chapters']
clips, durations, S, CLICKS = {}, {}, [], {}
for c in chapters:
    path = os.path.join(base, c['clip'])
    clips[c['key']] = base64.b64encode(open(path, 'rb').read()).decode()
    durations[c['key']] = round(dur(path), 3)
    S.append({'c': c['key'], 'url': c.get('url', ''), 'tag': c.get('tag', 'New'), 'h': c['title'], 's': c.get('subtitle', ''),
              'notes': c.get('notes', []), **({'bar': c['bar']} if c.get('bar') else {})})
    CLICKS[c['key']] = c.get('clicks', [])
also = tour.get('also', [])
also_html = ''
if also:
    items = '\n'.join(f'      <li><b>{html.escape(a["title"])}</b> <span>{html.escape(a["text"])}</span></li>' for a in also)
    also_html = (f'  <section class="more">\n    <h2>{html.escape(tour.get("also_heading", "Also new"))}</h2>\n'
                 f'    <p>{html.escape(tour.get("also_intro", "Smaller changes that did not get a clip."))}</p>\n'
                 f'    <ul>\n{items}\n    </ul>\n  </section>')
s = (s.replace('__TITLE__', html.escape(tour['title'])).replace('__HEADING__', tour.get('heading_html', html.escape(tour['title'])))
      .replace('__HOST__', html.escape(tour.get('host', 'example.com'))).replace('__HOST_JSON__', json.dumps(tour.get('host', 'example.com')))
      .replace('__ALSO__', also_html).replace('__CHAPTERS__', json.dumps(S, ensure_ascii=False))
      .replace('__DURATIONS__', json.dumps(durations)).replace('__CLIPS__', json.dumps(clips)))
if '--music' not in opt:
    open(out, 'w').write(s)
    print('wrote', out, len(s), '(silent)')
    sys.exit(0)
music, click = opt['--music'], opt['--click']
_m = open(opt['--bed']).read() if '--bed' in opt else ''
_g = lambda k, d: float(re.search(rf'^{k}\s*=\s*([\d.]+)', _m, re.M).group(1)) if re.search(rf'^{k}\s*=', _m, re.M) else d
CLICK_GAIN, MUSIC_GAIN = _g('CLICK_GAIN', 0.12), _g('MUSIC_GAIN', 0.85)


def sub(old, new, count=1):
    global s
    assert s.count(old) == count, (old, s.count(old))
    s = s.replace(old, new)


# styles
sub('  .time {', '''  .snd { position: absolute; top: 3%; right: 2%; display: flex; align-items: center; gap: .45em; border: 0; border-radius: 999px; background: var(--veil); color: var(--stage-text); font-size: clamp(11px, 1.5cqw, 15px); font-weight: 600; padding: .5em 1em; box-shadow: 0 0 0 1px var(--stage-muted); transition: opacity .3s; }
  .snd:hover { box-shadow: 0 0 0 1px var(--stage-accent); }
  .snd svg { width: 1.3em; height: 1.3em; fill: currentColor; }
  .snd.off { opacity: 0; pointer-events: none; }
  .time {''')

# markup: pill on the stage, mute button in the controls
sub('<div class="veil" id="veil"></div>',
    '<div class="veil" id="veil"></div>\n          <button class="snd off" id="snd" aria-label="Turn on sound"></button>')
sub('<button id="rp"', '<button id="mu" aria-label="Turn on sound" title="Sound (M)"></button>\n          <button id="rp"')
sub('<kbd>Space</kbd> pause', '<kbd>Space</kbd> pause · <kbd>M</kbd> sound')

# data
sub('const CLIPS = ', 'const MUSIC = "%s";\nconst CLICK = "%s";\nconst CLICKS = %s;\nconst MUSIC_GAIN = %s, CLICK_GAIN = %s;\nconst CLIPS = ' % (
    base64.b64encode(open(music, 'rb').read()).decode(),
    base64.b64encode(open(click, 'rb').read()).decode(),
    json.dumps(CLICKS), MUSIC_GAIN, CLICK_GAIN))

# audio engine, driven from the existing animation loop
sub("  const v = $('#v'), veil", r"""  const bytes = (b64) => { const b = atob(b64), a = new Uint8Array(b.length); for (let n = 0; n < b.length; n++) a[n] = b.charCodeAt(n); return a.buffer; };
  // Sound: one music bed that follows tour time, plus a soft tick on each click. On by default.
  const snd = { on: true, ac: null, out: null, music: null, click: null, src: null, fade: null, t0: 0, g0: 0, lastK: -1, lastT: 0 };
  const ICON_SOUND = '<svg viewBox="0 0 24 24"><path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3A4.5 4.5 0 0 0 14 8v8a4.5 4.5 0 0 0 2.5-4zM14 3.2v2.1a7 7 0 0 1 0 13.4v2.1a9 9 0 0 0 0-17.6z"/></svg>';
  const ICON_MUTED = '<svg viewBox="0 0 24 24"><path d="M3 9v6h4l5 5V4L7 9H3zm13.6 3 2.7-2.7-1.4-1.4-2.7 2.7-2.7-2.7-1.4 1.4 2.7 2.7-2.7 2.7 1.4 1.4 2.7-2.7 2.7 2.7 1.4-1.4z"/></svg>';
  async function soundInit() {
    const AC = window.AudioContext || window.webkitAudioContext;
    snd.ac = new AC(); snd.out = snd.ac.createGain(); snd.out.connect(snd.ac.destination);
    const dec = (b) => new Promise((ok, no) => snd.ac.decodeAudioData(b, ok, no));
    [snd.music, snd.click] = await Promise.all([dec(bytes(MUSIC)), dec(bytes(CLICK))]);
  }
  function musicStop() {
    if (!snd.src) return;
    const { src, fade } = snd, now = snd.ac.currentTime;
    fade.gain.cancelScheduledValues(now); fade.gain.setValueAtTime(fade.gain.value, now); fade.gain.linearRampToValueAtTime(0, now + 0.08);
    src.stop(now + 0.1); snd.src = null;
  }
  function musicStart(g) {
    musicStop();
    if (!snd.music || g >= snd.music.duration - 0.1) return;
    const now = snd.ac.currentTime, src = snd.ac.createBufferSource(), fade = snd.ac.createGain();
    src.buffer = snd.music; fade.gain.setValueAtTime(0, now); fade.gain.linearRampToValueAtTime(MUSIC_GAIN, now + 0.15);
    src.connect(fade).connect(snd.out); src.start(now, g);
    Object.assign(snd, { src, fade, t0: now, g0: g });
  }
  function tickSound() {
    if (!snd.ac || !snd.music) return;
    const src = snd.ac.createBufferSource(), g = snd.ac.createGain();
    src.buffer = snd.click; src.playbackRate.value = 0.9 + Math.random() * 0.2; g.gain.value = CLICK_GAIN * (0.94 + Math.random() * 0.12);
    src.connect(g).connect(snd.out); src.start();
  }
  const running = () => !!snd.ac && snd.ac.state === 'running';
  function paint() {
    const mu = document.querySelector('#mu'); mu.innerHTML = snd.on ? ICON_SOUND : ICON_MUTED; mu.setAttribute('aria-label', snd.on ? 'Turn off sound' : 'Turn on sound');
    document.querySelector('#snd').classList.toggle('off', !(snd.on && snd.music && !running()));
  }
  async function setSound(on) {
    snd.on = on;
    if (on && snd.ac && !running()) await snd.ac.resume().catch(() => {});
    if (!on && snd.src) musicStop();
    paint();
  }
  // Sound is on by default, but browsers keep audio locked until the viewer clicks or types in the page.
  // The first click or key anywhere unlocks it; the pill says so until then.
  const unlock = () => { if (snd.on && snd.ac && !running()) { snd.unlockedAt = performance.now(); snd.ac.resume().then(paint, paint); } };
  const soundKey = () => { if (snd.on && !running()) unlock(); else setSound(!snd.on); };
  addEventListener('pointerdown', unlock, true); addEventListener('keydown', unlock, true);
  // Paint before resuming: a blocked resume() stays pending until a gesture, it never rejects.
  soundInit().then(() => { snd.ac.onstatechange = paint; paint(); snd.ac.resume().then(paint, paint); }, () => { snd.on = false; paint(); });
  // Called every frame with the chapter, its clip time, tour time, and whether the tour means to be playing.
  function syncSound(k, t, g, playing) {
    const now = performance.now();
    if (k !== snd.lastK || t !== snd.lastT) snd.moved = now;
    if (!snd.on || !snd.music || !running()) { snd.lastK = k; snd.lastT = t; return; }
    // A stalled video counts as paused, so the music waits instead of stuttering.
    if (now - (snd.moved || 0) > 400) playing = false;
    if (!playing) musicStop();
    else if (!snd.src) musicStart(g);
    else { const drift = snd.g0 + snd.ac.currentTime - snd.t0 - g; if (Math.abs(drift) > 0.3) musicStart(g); }
    if (playing && k === snd.lastK && t > snd.lastT && t - snd.lastT < 0.25)
      (CLICKS[S[k].c] || []).forEach((at) => { if (at > snd.lastT && at <= t) tickSound(); });
    snd.lastK = k; snd.lastT = t;
  }
  const v = $('#v'), veil""")
sub("""    const paused = v.paused && !dragging && !(pending != null && autoplay);""",
    """    const paused = v.paused && !dragging && !(pending != null && autoplay);
    syncSound(i, t, g, !paused && !dragging && !v.ended);""")
sub("  v.onclick = toggle; pp.onclick = toggle;",
    """  // The click that unlocks sound shouldn't also pause the video.
  v.onclick = () => { if (performance.now() - (snd.unlockedAt || -1e9) > 600) toggle(); }; pp.onclick = toggle;
  $('#mu').onclick = soundKey; $('#snd').innerHTML = ICON_SOUND + '<span>Click anywhere for sound</span>'; $('#snd').onclick = () => setSound(true); paint();""")
sub("    if (e.key === ' ') { e.preventDefault(); toggle(); }",
    "    if (e.key === ' ') { e.preventDefault(); toggle(); }\n    if (e.key === 'm' || e.key === 'M') soundKey();")
open(out, 'w').write(s)
print('wrote', out, len(s))
