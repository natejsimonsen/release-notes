"""Mix music.mp3 + click.wav at the real click times, using CLICK_GAIN / MUSIC_GAIN from the bed script.

Usage: python mix.py <render_dir> <bed.py> <tour.json>   -> <render_dir>/preview_mix.wav
"""
import re, subprocess
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tour as _tour
import numpy as np
from scipy.io import wavfile
d, src, T = sys.argv[1], sys.argv[2], _tour.load(sys.argv[3])
txt = open(src).read()
cg = float(re.search(r'^CLICK_GAIN\s*=\s*([\d.]+)', txt, re.M).group(1))
mg = float(re.search(r'^MUSIC_GAIN\s*=\s*([\d.]+)', txt, re.M).group(1))
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{d}/music.mp3', '-f', 's16le', '-ac', '2', '-ar', '44100', '-'], capture_output=True, check=True).stdout
m = np.frombuffer(raw, np.int16).reshape(-1, 2).astype(float) / 32768 * mg
sr, c = wavfile.read(f'{d}/click.wav')
c = c.astype(float) / 32768
if c.ndim == 1: c = c[:, None]
for t in T['clicks']:
    i = int(t * sr); n = min(len(c), len(m) - i); m[i:i + n] += c[:n] * cg
wavfile.write(f'{d}/preview_mix.wav', sr, (np.clip(m, -1, 1) * 32767).astype(np.int16))
