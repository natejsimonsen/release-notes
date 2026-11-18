# Music bed and click sounds

## What owners wanted (and what annoyed them)

- Background music, no voices, subtle and slightly groovy; the video stays the star.
- A real chorus: the hook comes back 3-4 times, twice per chorus (line, then answer), verses calmer.
  Tracked by the motif detector (v1 had 1 clear hook in 93 s; the chorus version had 8).
- Then, on listening: "too annoying, fake sounding". Fixes that worked, in order:
  melody 25% quieter + its own long dark reverb; melody highs cut (2nd-order low-pass at 2 kHz) + warm
  low boost (+4 dB under 450 Hz) + 3-repeat darkening delay wash, 10% quieter again; band highs cut
  (hats 6.5 kHz, snare 3.8, keys 4.2, guitar 3.4, bass 1.8, kick 3 kHz) + longer 2 s room on everything;
  bass 45% quieter, rhythm guitar 25% quieter. Expect this direction: darker, wetter, quieter hook.
- Clicks: a soft wooden tap (700-2800 Hz noise + a short tonal body, 1.5 ms attack, 9 ms body, 3.5 kHz
  low-pass), randomized ±10% pitch and ±6% level per click so ten in a row do not sound mechanical.

## The example bed (`scripts/example_bed.py`)

Pure numpy/scipy, renders 93 s in ~15 s. Parts: plucked-string (Karplus-Strong) jazz-guitar comping,
Rhodes pad in quiet sections, round bass that ducks under the kick, light drums, a lead synth and
guitar-octave voice for the hook, a hall reverb only for the melody, a room for the band.
Song form is planned in bars against the chapter boundaries (`PLAN`, section table near the top).

Knobs at the top (what owner notes map to):

| Note | Knob |
|---|---|
| melody quieter/louder | `MEL_G` (amplitude; 0.75 = 25% quieter = -2.5 dB) |
| more melody reverb | `HALL_SEND`; delay wash `DLY_G` |
| bass / rhythm guitar level | `BASS_G`, `GTR_BED_G` |
| click level | `CLICK_GAIN` (player-side) |
| whole bed level | `MUSIC_GAIN` (player-side; the render is normalized to -20 LUFS) |
| darker / brighter | the per-part `lp(...)` cutoffs before the reverb send, master air lift |

Measure, don't guess: `MEL_REPORT=1 python bed.py <len> <dir>` prints melody dry/wet/total dB vs the band.
Loudness normalization rescales everything, so a part's change is relative to the rest; when you cut the
band, re-check that the melody still sits where the owner set it.

## Hooks you own

To quote a company jingle (instrumental only, and only if your company owns it): find the official ad,
isolate the vocal with Demucs (`python -m demucs --two-stems=vocals -n htdemucs -o sep ad.wav`), get word
times with faster-whisper (`word_timestamps=True`), pitch-track with `scripts/transcribe_hook.py`, and
read both repeats of the line. Write the result as a table (syllable, pitch, onset in beats, length) in
the polish brief, say which notes are uncertain, and transpose into the bed's key. Pyin on a full mix
is noise; always separate first.

## Levels that worked

- Bed at -20 LUFS integrated, true peak below -2 dBFS, LRA 2-4 LU.
- Clicks: median click peak ~+8 dB over the surrounding bed RMS; +6..+12 reads as a polite tick, >+15 pokes out.
- Tonal tilt about -3..-5 dB per octave above 250 Hz; after the owner's "less highs" passes it sat near
  -5 dB/oct to 8 kHz and steeper above.

## Player sound behaviour (`build_player.py` adds it)

- One AudioBufferSource for the bed, started at tour time; restarted only if it drifts >0.3 s from the
  video. A video that stops advancing for 400 ms counts as paused, so the bed waits instead of stuttering.
- Click ticks fire from a schedule when tour time crosses a click; jumps over 0.25 s (seeks) fire none.
- Sound on by default: the AudioContext is created and resumed at load. If the browser keeps it suspended,
  a "Click anywhere for sound" pill shows; the first pointerdown/keydown anywhere resumes it, and that
  first click on the video does not also pause it.
- Chrome never rejects a blocked `resume()`; the promise waits for a gesture. Paint the UI before
  awaiting it, or the pill never shows (this shipped once: readers had to find the speaker icon).
- Embed audio as MP3 (every browser decodes it). Playwright's bundled Chromium cannot decode AAC or play
  H.264; test with `channel: 'chrome'`.

## Preview MP4 for the owner

```
printf "file '%s'\n" clips/*.mp4 > list.txt   # in chapter order
ffmpeg -f concat -safe 0 -i list.txt -i renders/rN/preview_mix.wav -map 0:v -map 1:a \
  -vf scale=1920:-2 -c:v libx264 -preset veryfast -crf 26 -c:a aac -b:a 192k -shortest out/preview_vN.mp4
open out/preview_vN.mp4
```
