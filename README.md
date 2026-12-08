# release-notes

A Claude Code skill that turns "what shipped since X" into a 1-2 minute "What's new" video tour. It
records each headline feature headless in 4K, with a drawn cursor and click rings. It builds one
self-contained HTML player with chapters, captions and a seek bar. Optionally it adds a synthesized music
bed with click sounds, sound on by default, plus a multi-agent audio polish loop that "listens" with
measurement tools. It also drafts the announcement post.

The music part is expensive when you use the polish loop (about 20 subagents per run). The skill never
runs on its own; you start it with `/release-notes`.

## Install

As a plugin, in a Claude Code session:

```
/plugin marketplace add natejsimonsen/release-notes
/plugin install release-notes@release-notes
```

Or from a terminal: `claude plugin marketplace add natejsimonsen/release-notes`, then
`claude plugin install release-notes@release-notes`.

Or as a plain skill:

```
git clone https://github.com/natejsimonsen/release-notes /tmp/release-notes
cp -R /tmp/release-notes/skills/release-notes ~/.claude/skills/
```

Recording needs Node with `playwright-core` and Google Chrome. Audio needs ffmpeg and Python with
`numpy scipy librosa pillow matplotlib`; the listening tool also needs `torch demucs transformers`.

## Use

```
/release-notes [product-url] [--since YYYY-MM-DD] [--music] [--polish-rounds N]
```

1. It lists what shipped since the date and asks which features get a clip.
2. It records each clip (`scripts/record.mjs`) and shows you contact sheets.
3. It builds the player from `tour.json` (`scripts/build_player.py`).
4. With `--music`, it finds the clicks in the clips, renders a bed (`scripts/example_bed.py`), measures it
   (`scripts/render.sh`, `scripts/listen.py`), and opens a preview MP4 for you to hear.
5. On request, it runs the critic/editor polish loop, then takes your notes ("melody 25% quieter, more
   reverb") as measured changes.
6. It ships, verifies the live page in real Chrome, and drafts the announcement for you to post.

## What's inside

- `scripts/record.mjs`: CDP-screencast recorder (true 4K, cursor, click rings, cut/resume, caption marks).
- `scripts/build_player.py` + `player/template.html`: the tour page, with optional sound layer.
- `scripts/find_clicks.py`: finds click rings in clips for click-sound timing.
- `scripts/example_bed.py`: a synthesized jazz-guitar funk bed with a chorus hook (placeholder melody).
- `scripts/render.sh`, `analyze.py`, `listen.py`, `mix.py`: render, measure, and machine "ears"
  (CLAP audio-text scores, Demucs stems, hook detector, groove, reference balance).
- `scripts/transcribe_hook.py`: transcribe a jingle you own from an isolated stem.
- `scripts/test_player.mjs`: checks the page in real Chrome, including the autoplay-blocked case.
- `references/polish-loop.workflow.js`: the 3-critics + editor workflow.

Nothing here can actually hear. The tools turn audio into numbers and pictures; your ears decide.

## License

MIT
