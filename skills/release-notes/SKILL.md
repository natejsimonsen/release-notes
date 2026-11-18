---
name: release-notes
description: Make a "What's new" release-notes video tour - headless screen-recorded feature clips with a drawn cursor and click rings, an interactive chaptered HTML player, an optional synthesized music bed with click sounds (sound on by default), an optional multi-agent audio polish loop with machine "ears", and the announcement post. Use when the user says "release notes video", "what's new tour", "demo video of new features", "add music to the tour", or /release-notes. Never auto-trigger.
argument-hint: "[product-url] [--since YYYY-MM-DD] [--music] [--polish-rounds N]"
disable-model-invocation: true
metadata:
  author: Nate Simonsen
---

# Release notes tour

Turn "what shipped since X" into a 1-2 minute self-playing tour: one short clip per headline feature,
captions on the video, a chapter bar, an "also new" list, and (optionally) quiet music with click ticks.
Output is one self-contained HTML file (clips and audio embedded as base64) you can host anywhere that
renders HTML, plus a preview MP4 for listening.

Hard rules:

- Headless only. Close every browser you open, including on failure (`finally { browser.close() }`).
- Ask before any click that changes real data or settings in a shared account (theme apply, deletes,
  notifications), and before posting or publishing anything. Draft the announcement, never send it.
- Nobody here can hear. Say so when reporting audio work, and get the owner's ears on a preview MP4
  before every upload. Measure every requested change (dB, %), never eyeball it.
- Keep a copy of every shipped version (bed script + render) so any step can be rolled back.
- The multi-agent polish loop costs ~1.2-1.6M subagent tokens and ~45-60 min per 20 agents. Run it only
  when the user asks for it.

If `local/LOCAL.md` exists next to this file, read it first: it holds site-specific hosting, auth,
hooks and the owner's taste notes that do not belong in a shared skill.

## Workspace

Everything goes in `.release-notes/` in the cwd (or `/tmp/<name>/` when not in a repo):
`tour.json`, `clips/`, `audio/`, `renders/rN/`, `out/index.html`, `out/preview.mp4`, `NOTES.md`.
Write `NOTES.md` (goal, state, next step, version history) whenever work pauses.

Python needs numpy, scipy, librosa, pillow, matplotlib; the listening tool also needs torch, demucs and
transformers (CLAP). Make a venv with `uv venv && uv pip install ...`. Node needs `playwright-core`.

## Phase 1: pick the story

1. Find the cutoff: the last announcement (search chat/Slack for it) or the date the user gives.
2. List what shipped: `git log --since=<date> --no-merges -- <product paths>`, PR bodies via
   `git log --grep="(#N)"`, new packages via `git log --diff-filter=A --name-only -- '*/package.json'`.
   Count commits and authors for the intro line.
3. Pick 5-7 user-visible features for clips; everything else goes in the "also new" list (one line each).
   A changed feature people already know goes first as before/after. Show the list to the user.
4. Make demo data in a clearly named demo folder; never film real people's documents. Note it for
   cleanup and ask before deleting it at the end.

## Phase 2: record clips

`scripts/record.mjs <clips.mjs>` (CDP screencast, true 4K via device scale factor, drawn cursor, green
click ring on every mousedown, `cut()`/`resume()` to drop page loads, `mark()` for caption cues).
Details, API and the clip-writing rules owners asked for: `references/recording.md`.

Review every clip as a contact sheet before moving on:
`ffmpeg -i clip.mp4 -vf "fps=2,scale=640:-1,tile=5x6" -frames:v 1 sheet.png`, then Read it.

## Phase 3: build the player

Write `tour.json` (schema: `references/player.md`, example `tour.example.json`), then
`python scripts/build_player.py tour.json out/index.html` for a silent build. Screenshot it, check the
captions against the clips, iterate. For a deep visual pass, the `ui-polish-loop` skill works on it.

## Phase 4: sound (optional)

1. Click times: `python scripts/find_clicks.py audio/ clips/*.mp4`, then Read `clicks_sheet.png`. Drop
   false hits (toggle animations, terminal cursors), add missed ones by hand (rings vanish on green
   buttons: use the frame where the UI changes). Put the times in each chapter's `clicks`.
2. Bed: copy `scripts/example_bed.py`, set the hook (`MOTIF`) and re-plan sections to the chapter
   boundaries. A hook the user owns (a jingle) can be transcribed with `scripts/transcribe_hook.py`.
   Design rules and knobs: `references/audio.md`.
3. Render and measure: `scripts/render.sh bed.py renders/r0 tour.json`, then
   `python scripts/listen.py renders/r0 tour.json`. Read the PNGs. What the numbers mean:
   `references/listening-tools.md`.
4. Build with sound: `python scripts/build_player.py tour.json out/index.html --music renders/r0/music.mp3
   --click renders/r0/click.wav --bed bed.py`. Sound is on by default; the page unlocks on the first click
   or key when the browser blocks autoplay.
5. Preview for the owner: concat the clips and mux `preview_mix.wav` (command in `references/audio.md`),
   `open` it. Wait for their ears.

## Phase 5: polish loop (only when asked)

N rounds of 3 picky critics (mix engineer, genre arranger, "would I mute this" minimalist) plus 1 editor
who applies their notes, re-renders and must not regress the tool numbers. Script, brief template and
conflict rules: `references/polish-loop.md`. Load the `workflow-authoring` skill first.

## Phase 6: owner passes

Owners give notes like "melody 25% quieter, more reverb, less highs". Map each to a knob, change it,
measure it (the bed's `MEL_REPORT=1` prints melody vs band dB), render a new preview MP4, open it, and
upload only on their "upload". Keep `vN_candidate.py` copies. Knob map: `references/audio.md`.

## Phase 7: ship

Upload, then verify the live copy: the embedded audio hash matches the render, real Chrome plays it,
and the host's iframe does not block it. Autoplay limits, host-side `allow="autoplay"`, and test
recipes: `references/shipping.md`.

## Phase 8: announce

Draft a short post: one bottom-line sentence, the link, 5-6 one-line feature shout-outs, where to send
feedback. Show the exact text; the user posts it.

## Report

Lead with what is live or ready to hear, then at most five bullets: what changed (with measured
numbers), what was verified and how, what still needs the owner's ears, and how to roll back.
