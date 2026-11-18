# Machine "ears"

Nothing in this loop can hear. These tools turn audio into numbers and pictures that agents can reason
about. Tell the user that plainly; their ears are the final test.

## render.sh  ->  analyze.py

`scripts/render.sh bed.py renders/rN tour.json` renders, normalizes to -20 LUFS (MP3), mixes clicks at their
real times into `preview_mix.wav`, and prints:

- LOUDNESS: integrated LUFS, LRA, true peak (ffmpeg ebur128).
- BALANCE: dB per octave band. Spikes or a rising top end mean harshness.
- STEREO: side/mid energy (-12..-6 dB is natural width).
- SECTIONS: RMS and crest factor per chapter (is there an arc? are quiet chapters quieter?).
- VARIETY: chroma similarity between consecutive 10 s windows (0.99 everywhere = the same loop forever)
  and timbre change.
- CLICKS: click peak vs surrounding bed RMS.
- Images: `spectrogram_full.png`, `spectrogram_0-20s.png` with chapter lines.

## listen.py

`python scripts/listen.py renders/rN tour.json [--fast]` (~25 s; `--fast` skips the stem split):

- CLAP (laion/clap-htsat-unfused, a neural audio-text model) scores each 10 s window against good and bad
  descriptions, and similarity to a reference instrumental if `audio.reference_wav` is set. Compare across
  rounds, not as absolutes. Sanity check from real use: the finished funk bed scored good-bad +0.30..+0.34
  and ref-sim 0.66..0.78; a square-wave chiptune scored -0.14 and ref-sim 0.14. It separates genres and
  cheapness well; it does not judge taste or repetition fatigue.
- STEMS: Demucs splits the mix like a listener separates layers (drums, bass, other, vocals-like) with
  level per chapter. A synth lead lands in "other", not "vocals".
- MOTIF: pitch-tracks the melodic stems and lists each place the hook's interval shape is heard (exact or
  near). The best check that a chorus hook is actually audible. Quieter, wetter, darker melodies score
  fewer hits (8 -> 2 after the owner's "more subtle" pass); that is the trade-off, not a bug.
- GROOVE: drum onsets per second per chapter (busyness), off-beat position (swing).
- REFERENCE: tonal balance vs the reference track.
- Images: `listen_pitch.png` (melody contour with hits), `listen_chroma.png` (harmony), `listen_loudness.png`.

## Setting up the reference

If the owner wants it to sound like a known track they own, split it with Demucs and point
`audio.reference_wav` at `no_vocals.wav`. Keep references out of git.
