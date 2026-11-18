"""Machine 'ears' for a render. Run after run.sh (needs preview_mix.wav, music.wav in <dir>).

Usage: python listen.py <render_dir> <tour.json> [--fast]
  1. CLAP (laion/clap-htsat-unfused, a neural audio-text model): per-10 s scores against descriptions,
     plus similarity to a reference instrumental (tour.json audio.reference_wav), if given.
  2. Stems: Demucs splits the mix the way a listener separates it (drums / bass / other / "vocals" = lead-like).
     Level of each stem per chapter shows what dominates. (skipped with --fast)
  3. Motif detector: pitch-tracks the lead-like stems and searches for the hook's interval shape
     (tour.json audio.motif_intervals, e.g. [-2, 0, -5]), reports every place a listener would hear it.
  4. Groove: onset density per chapter (busyness) and swing ratio from the drum stem.
  5. Reference: tonal balance vs the reference instrumental, if given.
  Images: listen_pitch.png (melody contour, motif hits), listen_chroma.png (harmony over time), listen_loudness.png.
"""
import os, subprocess, sys, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tour as _tour
warnings.filterwarnings('ignore')
os.environ.setdefault('TRANSFORMERS_VERBOSITY', 'error')
import numpy as np, librosa

d = sys.argv[1]
T = _tour.load(sys.argv[2])
fast = '--fast' in sys.argv
REF = T['reference_wav']
CHAPTERS = T['bounds']
MOTIF = T['motif_intervals']
mix, sr = librosa.load(f'{d}/preview_mix.wav', sr=22050, mono=True)
ref = librosa.load(REF, sr=22050, mono=True)[0] if REF else None


def chap_of(t):
    for (n, a), (_, b) in zip(CHAPTERS, CHAPTERS[1:]):
        if a <= t < b:
            return n
    return 'end'


# ---------- 1. CLAP ----------
PROMPTS = {'good': T['clap_good'], 'bad': T['clap_bad']}
try:
    import torch
    from transformers import ClapModel, ClapProcessor
    torch.set_num_threads(4)
    model = ClapModel.from_pretrained('laion/clap-htsat-unfused').eval()
    proc = ClapProcessor.from_pretrained('laion/clap-htsat-unfused')
    texts = PROMPTS['good'] + PROMPTS['bad']

    def emb_audio(chunks):
        a = [librosa.resample(c, orig_sr=22050, target_sr=48000) for c in chunks]
        with torch.no_grad():
            e = model.get_audio_features(**proc(audio=a, sampling_rate=48000, return_tensors='pt'))
        e = getattr(e, 'pooler_output', e)
        return torch.nn.functional.normalize(e, dim=-1)

    with torch.no_grad():
        te = model.get_text_features(**proc(text=texts, return_tensors='pt', padding=True))
    te = torch.nn.functional.normalize(getattr(te, 'pooler_output', te), dim=-1)
    win = 10 * 22050
    starts = list(range(0, len(mix) - win + 1, win))
    ae = emb_audio([mix[s:s + win] for s in starts])
    sim = (ae @ te.T).numpy()
    if ref is not None:
        re_ = emb_audio([ref[s:s + win] for s in range(0, len(ref) - win + 1, win)]).mean(0, keepdim=True)
        re_ = torch.nn.functional.normalize(re_, dim=-1)
        refsim = (ae @ re_.T).numpy()[:, 0]
    else:
        refsim = np.full(len(starts), np.nan)
    ng = len(PROMPTS['good'])
    print('CLAP      neural audio-text match per 10 s window (cosine; compare windows and rounds, not absolute values)')
    print('          window   good   bad   good-bad  ref-sim  top description')
    for k, s in enumerate(starts):
        g, b = sim[k, :ng].mean(), sim[k, ng:].mean()
        top = texts[int(np.argmax(sim[k]))]
        print(f'          {s / 22050:5.0f}s  {g:5.3f}  {b:5.3f}  {g - b:+6.3f}   {refsim[k]:5.3f}  {top}')
    print(f'          MEAN good-bad {np.mean(sim[:, :ng].mean(1) - sim[:, ng:].mean(1)):+.3f} | similarity to reference {np.nanmean(refsim) if ref is not None else float('nan'):.3f}')
    print('          per description (mean over windows):')
    for j, t in enumerate(texts):
        print(f'            {"+" if j < ng else "-"} {sim[:, j].mean():.3f}  {t}')
except Exception as e:  # noqa
    print('CLAP failed:', e)

# ---------- 2. stems ----------
stem_dir = f'{d}/stems/htdemucs/preview_mix'
stems = {}
if not fast:
    if not os.path.exists(f'{stem_dir}/drums.wav'):
        subprocess.run([sys.executable, '-m', 'demucs', '-n', 'htdemucs', '-o', f'{d}/stems', f'{d}/preview_mix.wav'],
                       capture_output=True)
    for n in ['drums', 'bass', 'other', 'vocals']:
        if os.path.exists(f'{stem_dir}/{n}.wav'):
            stems[n] = librosa.load(f'{stem_dir}/{n}.wav', sr=22050, mono=True)[0]
    if stems:
        rmsdb = lambda a: 20 * np.log10(np.sqrt(np.mean(a ** 2)) + 1e-9)
        print('STEMS     Demucs split, RMS dB per chapter (what a listener hears as each layer; "vocals" = lead-like melodic parts)')
        print('          chapter   ' + '  '.join(f'{n:>7s}' for n in stems))
        for (name, a), (_, b) in zip(CHAPTERS, CHAPTERS[1:]):
            row = [rmsdb(stems[n][int(a * sr):int(b * sr)]) for n in stems]
            print(f'          {name:8s}  ' + '  '.join(f'{v:7.1f}' for v in row))
        print(f'          files: {stem_dir}/*.wav')

# ---------- 3. motif detector ----------
lead = (stems.get('vocals', 0) + stems.get('other', 0)) if stems else mix
if isinstance(lead, int):
    lead = mix
hop = 256
f0, vflag, vprob = librosa.pyin(lead, fmin=150, fmax=1400, sr=sr, frame_length=2048, hop_length=hop)
tt = librosa.times_like(f0, sr=sr, hop_length=hop)
midi = librosa.hz_to_midi(f0)
notes, cur = [], None
for k in range(len(midi)):
    m = midi[k]
    ok = vflag[k] and vprob[k] > 0.35 and np.isfinite(m)
    q = int(np.round(m)) if ok else None
    if cur and q is not None and abs(q - cur['p']) == 0:
        cur['e'] = tt[k]
        continue
    if cur and cur['e'] - cur['s'] >= 0.09:
        notes.append(cur)
    cur = {'s': tt[k], 'e': tt[k], 'p': q} if q is not None else None
if cur and cur['e'] - cur['s'] >= 0.09:
    notes.append(cur)
hits = []
n_iv = len(MOTIF)
for k in range(len(notes) - n_iv):
    grp = notes[k:k + n_iv + 1]
    iv = tuple(y['p'] - x['p'] for x, y in zip(grp, grp[1:]))
    if grp[-1]['s'] - grp[0]['s'] > 0.65 * n_iv + 0.6:  # too spread out to be heard as one phrase
        continue
    exact = iv == tuple(MOTIF)
    # near: the first steps within a semitone, the leap within two
    near = all(abs(x - y) <= (2 if abs(y) >= 4 else 1) for x, y in zip(iv, MOTIF))
    if exact or near:
        hits.append((grp[0]['s'], 'exact' if exact else 'near', [librosa.midi_to_note(x['p']) for x in grp]))
merged = []
for h in hits:
    if not merged or h[0] - merged[-1][0] > 1.0:
        merged.append(h)
print(f'MOTIF     "{T["motif_name"]}" shape {tuple(MOTIF)} heard {sum(1 for h in merged if h[1] == "exact")}x exact, {sum(1 for h in merged if h[1] == "near")}x near, from the pitch track of the lead-like stems:')
for t0, kind, ns in merged:
    print(f'          {t0:6.2f}s  {chap_of(t0):6s} {kind:5s} {" ".join(ns)}')
voiced = np.mean(vflag & (vprob > 0.35))
print(f'          melody present (confidently pitched) {100 * voiced:.0f}% of the time')

# ---------- 4. groove ----------
dr = stems.get('drums', mix)
on = librosa.onset.onset_detect(y=dr, sr=sr, units='time', backtrack=False)
tempo = float(np.atleast_1d(librosa.beat.beat_track(y=mix, sr=sr)[0])[0])
print(f'GROOVE    tempo estimate {tempo:.0f} BPM (may read double/half); drum onsets per second by chapter:')
print('          ' + '  '.join(f'{n} {np.sum((on >= a) & (on < b)) / (b - a):.1f}' for (n, a), (_, b) in zip(CHAPTERS, CHAPTERS[1:])))
_, beats = librosa.beat.beat_track(y=mix, sr=sr, units='time')
ratios = []
for b0, b1 in zip(beats, beats[1:]):
    mids = on[(on > b0 + 0.05 * (b1 - b0)) & (on < b1 - 0.05 * (b1 - b0))]
    for m in mids:
        r = (m - b0) / (b1 - b0)
        if 0.4 < r < 0.75:
            ratios.append(r)
if ratios:
    print(f'          off-beat position median {np.median(ratios):.2f} of the beat (0.50 straight, ~0.58-0.62 light swing, 0.67 triplet)')

# ---------- 5. reference balance ----------
def octaves(y):
    S = np.abs(librosa.stft(y, n_fft=4096)) ** 2
    f = librosa.fft_frequencies(sr=22050, n_fft=4096)
    p = S.mean(1)
    tot = p.sum()
    return [10 * np.log10(p[(f >= lo) & (f < hi)].sum() / tot + 1e-12) for lo, hi in BANDS]
BANDS = [(30, 120), (120, 500), (500, 2000), (2000, 8000), (8000, 11000)]
if ref is not None:
    mo, ro = octaves(mix), octaves(ref)
    print('REFERENCE tonal balance vs the reference instrumental (dB share; diff = ours - theirs):')
    for (lo, hi), a, b in zip(BANDS, mo, ro):
        print(f'          {lo:>5}-{hi:<5} ours {a:6.1f}  ref {b:6.1f}  diff {a - b:+5.1f}')

# ---------- images ----------
try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(18, 4), dpi=80)
    ax.plot(tt, np.where(vprob > 0.35, midi, np.nan), lw=1)
    for t0, kind, _ in merged:
        ax.axvline(t0, color='g' if kind == 'exact' else 'orange', alpha=.6)
    for _, c in CHAPTERS:
        ax.axvline(c, color='k', lw=.6, ls=':')
    ax.set_ylabel('MIDI'); ax.set_title('Lead-like melody pitch (green = exact motif, orange = near, dotted = chapters)')
    fig.tight_layout(); fig.savefig(f'{d}/listen_pitch.png'); plt.close(fig)
    ch = librosa.feature.chroma_cqt(y=(stems.get('other', mix) + stems.get('bass', 0)) if stems else mix, sr=sr, hop_length=2048)
    fig, ax = plt.subplots(figsize=(18, 3.5), dpi=80)
    import librosa.display
    librosa.display.specshow(ch, sr=sr, hop_length=2048, x_axis='time', y_axis='chroma', ax=ax)
    for _, c in CHAPTERS:
        ax.axvline(c, color='w', lw=.6)
    ax.set_title('Harmony over time (chroma)'); fig.tight_layout(); fig.savefig(f'{d}/listen_chroma.png'); plt.close(fig)
    st = librosa.feature.rms(y=mix, frame_length=int(3 * sr), hop_length=int(0.5 * sr))[0]
    fig, ax = plt.subplots(figsize=(18, 3), dpi=80)
    ax.plot(np.arange(len(st)) * 0.5, 20 * np.log10(st + 1e-9))
    for _, c in CHAPTERS:
        ax.axvline(c, color='k', lw=.6, ls=':')
    ax.set_title('3 s loudness (dB) over time'); fig.tight_layout(); fig.savefig(f'{d}/listen_loudness.png'); plt.close(fig)
    print(f'IMAGES    {d}/listen_pitch.png, {d}/listen_chroma.png, {d}/listen_loudness.png')
except Exception as e:  # noqa
    print('images failed:', e)
