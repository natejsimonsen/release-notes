# Audio polish loop (opt-in, expensive)

Each round: 3 critics review the current render in parallel, then 1 editor applies the notes, re-renders
and checks the numbers. 5 rounds = 20 agents, about 1.2-1.6M subagent tokens and 45-60 minutes.
Scores from real runs: 3 -> 6.5 (first loop, from a plain groove) and 4 -> 7 (chorus loop).
Run it only when the user asks. Load the `workflow-authoring` skill before calling Workflow.

## Setup

1. `<work>/bed.py` (copy of `scripts/example_bed.py` or the current bed), `<work>/tour.json` (with
   `clicks` and `audio.motif_intervals`), and a baseline render in `<work>/renders/r0`.
2. `<work>/BRIEF.md` from the template below. The brief is the only context the agents share; put the
   owner's words in it.
3. Run `references/polish-loop.workflow.js` with
   `args: { work: '<abs work dir>', skill: '<abs path to scripts/>', python: '<venv python>', rounds: 5 }`.
4. When it finishes, render fresh into `renders/final`, compare to the last round, build, and make a
   preview MP4 for the owner. Read the editors' `CHANGES.md` for the summary.

## Roles and conflict rules

- Mix engineer: balance, low end, tone of each part, masking, harshness, clicks against the bed.
- Arranger (genre specialist): groove, voicings, song form against the chapters, the hook as a chorus.
- Annoyance critic: fatigue, busyness, cheesy or shrill timbres, the first second (sound is on by default).
- Editor: busyness vetoes from the annoyance critic win, except on what the owner explicitly asked for
  (there the arranger leads). Few well-done changes per round. Must re-render, run both tools, and fix or
  revert anything that made the motif hits or CLAP good-bad clearly worse. Keeps `music_before.py`.
- Every agent MUST run render.sh and listen.py (full mode) and Read the images. Prompts ask for concrete
  fixes with numbers, grounded in tool output, and a stated confidence ("nobody can listen").
- Late rounds favour refinement and removal over new ideas.

## BRIEF.md template

```markdown
# Brief: background music for <tour name>
## What this is
<length> s interactive tour of <N> silent screen-recording chapters, no voiceover. The bed and soft UI
clicks are the only audio. Sound is on by default, so the first second must be pleasant.
Chapter boundaries (tour seconds): <key start, ...>. Click times: tour.json.
## What the owner wants
<their words: genre, mood, "not annoying", references>
## The hook
<table: syllable/note, pitch, onset in beats, length; tempo and key of the source; which notes are uncertain;
"transpose freely, keep the shape">
## Goal (this run)
<the specific ask, e.g. "make the hook a chorus that returns 3-4 times, verses calmer, jazz-guitar funk bed">
## Files
bed.py (run: python bed.py <seconds> <out_dir>; CLICK_GAIN/MUSIC_GAIN at top), render.sh, listen.py
(what each prints, with the sanity numbers from references/listening-tools.md), renders/ (rN/CHANGES.md).
## Hard limits
Nobody can listen: judge from code, numbers, images; say how sure you are. Keep length, 44.1 kHz stereo,
fade in under 1 s, fade out at the end. No vocals or formant synthesis, no samples or downloads; the only
quoted material is a hook the owner owns. Render under ~60 s.
```

## Lessons

- Give the critics measurable targets (hook hits, CLAP good-bad, reference similarity, LUFS, click ratio).
  Without the listening tool the first loop never noticed the hook was buried.
- Agents optimize what they can measure: after the loop, owners still found it "too annoying, fake
  sounding". Plan for owner passes (darker, wetter, quieter melody) after any loop.
