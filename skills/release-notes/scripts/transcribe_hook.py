"""Transcribe a sung or played hook you own (a jingle, a theme) into notes.

Usage: python transcribe_hook.py <vocals_or_lead.wav> [start_s end_s]
Best on an isolated stem: run `python -m demucs --two-stems=vocals -n htdemucs -o sep <song.wav>` first and
pass sep/htdemucs/<song>/vocals.wav. For word timings, run faster-whisper with word_timestamps=True on the
same stem (load the audio with librosa at 16 kHz and pass the array; its own decoder may fail on new PyAV).
Prints onset, length, note and pyin voicing confidence; trust p > 0.5 and cross-check both repeats of the line.
"""
import sys
import numpy as np, librosa
y, sr = librosa.load(sys.argv[1], sr=22050)
if len(sys.argv) > 3:
    y = y[int(float(sys.argv[2]) * sr):int(float(sys.argv[3]) * sr)]
h, _ = librosa.effects.hpss(y)
f0, vflag, vprob = librosa.pyin(h, fmin=110, fmax=900, sr=sr, frame_length=2048, hop_length=256)
t = librosa.times_like(f0, sr=sr, hop_length=256)
names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
midi = np.where(vflag, np.round(librosa.hz_to_midi(np.nan_to_num(f0, nan=1))), -1)
# collapse into notes >= 70 ms
segs, cur, st = [], None, 0
for k, m in enumerate(list(midi) + [-2]):
    if m != cur:
        if cur is not None and cur >= 0 and t[min(k, len(t) - 1)] - t[st] >= 0.07:
            segs.append((t[st], t[min(k, len(t) - 1)] - t[st], int(cur), float(np.nanmean(vprob[st:k]))))
        cur, st = m, k
for s, d, m, p in segs:
    print(f'{s:6.2f} {d:5.2f} {names[m % 12]}{m // 12 - 1} ({m}) p={p:.2f}')
