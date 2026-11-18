"""Measure a render: loudness, tonal balance, per-chapter level, repetition, click balance, spectrogram images.

Usage: python analyze.py <render_dir> <tour.json>   (expects music.mp3 and preview_mix.wav from render.sh)
"""
import subprocess, re
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tour as _tour
import numpy as np
from scipy.io import wavfile
from scipy.signal import welch

d = sys.argv[1]
T = _tour.load(sys.argv[2])
CHAPTERS = T['bounds']
CLICK_TIMES = T['clicks']


def ebur(path):
    out = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    summ = out[out.rfind('Summary'):]
    I = float(re.search(r'I:\s+(-?[\d.]+)', summ).group(1))
    LRA = float(re.search(r'LRA:\s+(-?[\d.]+)', summ).group(1))
    TP = float(re.search(r'Peak:\s+(-?[\d.]+)', summ).group(1))
    return I, LRA, TP


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 's16le', '-ac', '2', '-ar', '44100', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).reshape(-1, 2).astype(float) / 32768


sr = 44100
I, LRA, TP = ebur(f'{d}/music.mp3')
print(f'LOUDNESS  integrated {I:.1f} LUFS (target -20 ±1) | LRA {LRA:.1f} LU | true peak {TP:.1f} dBFS (keep < -2)')
x = load(f'{d}/music.mp3')
mono = x.mean(1)
f, p = welch(mono, sr, nperseg=8192)
tot = p.sum()
print('BALANCE   dB per octave, relative (gentle tilt ~ -3..-5 dB/oct above 250 Hz is warm/natural):')
for lo, hi in [(20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 16000)]:
    m = (f >= lo) & (f < hi)
    print(f'          {lo:>5}-{hi:<5} {10 * np.log10(p[m].sum() / tot / np.log2(hi / lo)):6.1f}')
side = (x[:, 0] - x[:, 1]) / 2
mid = (x[:, 0] + x[:, 1]) / 2
print(f'STEREO    side/mid energy {10 * np.log10((side ** 2).sum() / (mid ** 2).sum() + 1e-12):.1f} dB (≈-12..-6 is a natural width)')
rms = lambda a: 20 * np.log10(np.sqrt(np.mean(a ** 2)) + 1e-12)
print('SECTIONS  RMS dB per chapter (arc check):')
for (name, a), (_, b) in zip(CHAPTERS, CHAPTERS[1:]):
    seg = mono[int(a * sr):int(b * sr)]
    print(f'          {name:6s} {a:5.1f}-{b:5.1f}s  {rms(seg):6.1f}  crest {20 * np.log10(np.max(np.abs(seg)) / (np.sqrt(np.mean(seg ** 2)) + 1e-12)):.1f} dB')
# repetition: chroma similarity between successive 4-bar windows
try:
    import librosa
    y = librosa.resample(mono.astype(np.float32), orig_sr=sr, target_sr=22050)
    tempo, _ = librosa.beat.beat_track(y=y, sr=22050)
    ch = librosa.feature.chroma_cqt(y=y, sr=22050, hop_length=512)
    mf = librosa.feature.mfcc(y=y, sr=22050, n_mfcc=13, hop_length=512)
    win = int(10.0 * 22050 / 512)
    sims_c, sims_t = [], []
    for k in range(0, ch.shape[1] - 2 * win, win):
        a, b = ch[:, k:k + win].mean(1), ch[:, k + win:k + 2 * win].mean(1)
        sims_c.append(float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)))
        a, b = mf[1:, k:k + win].mean(1), mf[1:, k + win:k + 2 * win].mean(1)
        sims_t.append(float(np.linalg.norm(a - b)))
    print(f'TEMPO     detected ~{float(np.atleast_1d(tempo)[0]):.0f} BPM')
    print('VARIETY   10 s window to next: harmony similarity (1.0 = identical) / timbre change (bigger = more change)')
    print('          ' + ' '.join(f'{s:.2f}' for s in sims_c))
    print('          ' + ' '.join(f'{s:.1f}' for s in sims_t))
    # brightness / harshness over time
    cent = librosa.feature.spectral_centroid(y=y, sr=22050, hop_length=512)[0]
    print(f'BRIGHT    spectral centroid median {np.median(cent):.0f} Hz, 95th pct {np.percentile(cent, 95):.0f} Hz')
except Exception as e:  # noqa
    print('librosa analysis failed:', e)
# click balance in the preview mix
pm = load(f'{d}/preview_mix.wav').mean(1)
ratios = []
for t in CLICK_TIMES:
    i = int(t * sr)
    clk = pm[i:i + int(0.03 * sr)]
    bed = mono[max(0, i - int(0.4 * sr)):i]
    ratios.append(20 * np.log10(np.max(np.abs(clk)) + 1e-9) - rms(bed))
print(f'CLICKS    {len(CLICK_TIMES)} clicks; click peak minus surrounding music RMS: median {np.median(ratios):.1f} dB, range {min(ratios):.1f}..{max(ratios):.1f} dB')
print('          (rough guide: ~+6..+12 dB reads as a clear but polite tick over a quiet bed; >+15 dB pokes out)')
# spectrogram images
try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import librosa.display
    for name, a, b in [('spectrogram_full.png', 0, T['duration'] + 0.5), ('spectrogram_0-20s.png', 0, 20)]:
        seg = librosa.resample(pm[int(a * sr):int(b * sr)].astype(np.float32), orig_sr=sr, target_sr=22050)
        S = librosa.amplitude_to_db(np.abs(librosa.stft(seg, n_fft=2048, hop_length=256)), ref=np.max)
        fig, ax = plt.subplots(figsize=(16, 5), dpi=90)
        librosa.display.specshow(S, sr=22050, hop_length=256, x_axis='time', y_axis='log', ax=ax, vmin=-80, vmax=0)
        for _, c in CHAPTERS:
            if a <= c <= b:
                ax.axvline(c - a, color='w', lw=0.8)
        ax.set_title(f'{name} (white lines = chapter boundaries)')
        fig.tight_layout(); fig.savefig(f'{d}/{name}'); plt.close(fig)
    print(f'IMAGES    {d}/spectrogram_full.png, {d}/spectrogram_0-20s.png')
except Exception as e:  # noqa
    print('spectrogram failed:', e)
