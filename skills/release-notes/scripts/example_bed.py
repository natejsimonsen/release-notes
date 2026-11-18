"""Example bed: a subtle jazz-guitar R&B-funk track with a repeated chorus hook, and a soft UI click.
No samples, all synthesized (numpy/scipy). This is the end state of a 40-agent polish loop on a 93 s,
six-chapter tour; copy it, then swap MOTIF for your own hook and re-plan the bars (PLAN, the
chapter-aligned sections) for your tour's length. Knobs at the top are the ones owners asked for.

Usage: python example_bed.py <total_seconds> <out_dir>
Writes music.wav (stereo, 44.1k) and click.wav (mono).
"""
import os
import sys
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve

SR = 44100
# Player mix levels (read by run.sh and the page build): click tick gain vs. music gain.
CLICK_GAIN = 0.105
MUSIC_GAIN = 0.85
# Melody (lead + guitar-octave hook) level vs. the band, and its hall-reverb send.
MEL_G = 0.547
HALL_SEND = 1.4
DLY_G = 0.32
# Band part levels: bass and the rhythm (comping) guitar.
BASS_G = 0.55
GTR_BED_G = 0.75
BPM = 98
BEAT = 60 / BPM
BAR = 4 * BEAT
S16 = BEAT / 4
PRESENCE = 0.0  # master 0.9-2.4 kHz lift amount (off: that band was already hot vs the reference)
SWING = 0.17  # fraction of a 16th the off-16ths are pushed late
rng = np.random.default_rng(7)

total = float(sys.argv[1])
out = sys.argv[2]
N = int((total + 0.5) * SR)
# buses: 'main', 'snr' (snare/rim), 'gtr' and 'lead' go to the reverb at their own send levels, 'rhodes' is
# high-passed then reverbed, 'lead' also feeds a dotted-8th delay, 'dry' (kick) and 'bass' skip the reverb
BUS = {k: np.zeros((2, N)) for k in ('main', 'rhodes', 'gtr', 'dry', 'bass', 'lead', 'leadnd', 'snr', 'oct')}
KICKS = []


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], 'bandpass', fs=SR, output='sos'), x)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, 'lowpass', fs=SR, output='sos'), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, 'highpass', fs=SR, output='sos'), x)


def tail(x, sec=0.015):
    """Cosine fade on the last `sec` of a buffer so nothing ends in a click."""
    m = min(len(x), int(sec * SR))
    x[len(x) - m:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, m)))
    return x


def put(sig, t, gain=1.0, pan=0.0, bus='main', human=False):
    if human:
        t += rng.uniform(-0.003, 0.003) if human is True else human
        gain *= 1 + rng.uniform(-0.08, 0.08)
    i = int(t * SR)
    if i >= N or i < 0:
        return
    sig = sig[: N - i]
    a = np.pi / 4 * (pan + 1)
    B = BUS[bus]
    B[0, i:i + len(sig)] += sig * gain * np.cos(a)
    B[1, i:i + len(sig)] += sig * gain * np.sin(a)


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def t16(bar, s):
    t = bar * BAR + s * S16
    return t + (SWING * S16 if s % 2 else 0)


# ---- instruments -------------------------------------------------------
def kick():
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    f = 54 + 110 * np.exp(-t / 0.03)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * env(n, 0.002, 0.08)
    x += 0.15 * np.sin(2 * ph) * env(n, 0.001, 0.035)  # 108-160 Hz knock, light so the bass owns 110-160
    m = int(0.004 * SR)  # beater so it reads on laptop speakers
    x[:m] += 0.08 * bp(rng.standard_normal(m), 1500, 3000) * np.hanning(2 * m)[m:]
    return tail(x)


def snare(ghost=False):
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    body = 0.6 * np.sin(2 * np.pi * np.cumsum(185 + 40 * np.exp(-t / 0.012)) / SR) * env(n, 0.001, 0.04)
    nz = bp(rng.standard_normal(n), 1500, 4500) * env(n, 0.001, 0.06 if not ghost else 0.03)
    return tail(lp(0.5 * body + 0.7 * nz, 4500))


def rim():
    n = int(0.06 * SR)
    t = np.arange(n) / SR
    x = 0.6 * np.sin(2 * np.pi * 600 * t) * env(n, 0.0005, 0.006)  # body and noise kept off the click's 988 Hz
    x += bp(rng.standard_normal(n), 1200, 3000) * env(n, 0.0005, 0.005)
    return tail(lp(x, 5000))


def hat(open_=False):
    n = int((0.3 if open_ else 0.06) * SR)
    nz = lp(hp(rng.standard_normal(n), 6000, 2), 10000)
    return tail(0.8 * nz * env(n, 0.001, 0.12 if open_ else 0.022), 0.01)  # x0.8: the peakiest ticks in the mix


def bass(m, dur):
    n = int((dur + 0.08) * SR)
    t = np.arange(n) / SR
    f = hz(m)
    h2 = 0.30 if m < 46 else 0.20  # low roots keep their laptop octave, C3/B2 and up stop stacking at 250 Hz
    x = np.sin(2 * np.pi * f * t) + h2 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)
    x += sum(0.5 / k * np.sin(2 * np.pi * f * k * t) for k in range(3, 9) if f * k < 8000) * np.exp(-t / 0.07)  # finger bite
    e = np.minimum(1, t / 0.004) * np.exp(-t / 0.32)
    e[t > dur] *= np.exp(-(t[t > dur] - dur) / 0.02)
    pluck = 1 + 0.6 * np.exp(-t / 0.03)
    return tail(np.tanh(0.9 * x * pluck) * e * 0.8)


def rhodes(m, dur, vel=1.0):
    n = int((dur + 0.6) * SR)
    t = np.arange(n) / SR
    f = hz(m)
    idx = (1.4 * vel + 0.1) * np.exp(-t / 0.25) + 0.45  # bark on the attack, sustain keeps some 2nd/3rd
    x = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t))
    tine = 0.07 * vel * np.sin(2 * np.pi * f * 6.0 * t) * np.exp(-t / 0.03)
    e = np.minimum(1, t / 0.003) * np.exp(-t / 1.4)
    rel = t > dur
    e[rel] *= np.exp(-(t[rel] - dur) / 0.12)
    return tail((x + tine) * e)


def chord_rhodes(notes, dur, vel):
    return sum(rhodes(m, dur, vel) for m in notes) / len(notes)


def ks(m, dur, damp=0.997, bright=0.4):
    """Karplus-Strong string: a clean hollow-body note. Lowpassed noise burst into a damped delay loop."""
    from scipy.signal import lfilter
    L = max(2, int(round(SR / hz(m) - 0.5)))  # the 2-tap average adds half a sample of delay
    n = int((dur + 0.06) * SR)
    x = np.zeros(n)
    ex = lp(rng.standard_normal(L), 1200 + 2000 * bright, 2)
    p = max(1, L // 6)  # pluck point ~1/6 of the string: comb notch, rounder neck-pickup tone
    ex = ex - np.roll(ex, p)
    x[:L] = ex
    a = np.zeros(L + 2)
    a[0], a[L], a[L + 1] = 1, -0.5 * damp, -0.5 * damp
    y = lfilter([1.0], a, x)
    rel = np.arange(n) / SR > dur
    y[rel] *= np.exp(-np.arange(rel.sum()) / SR / 0.015)
    return tail(y)


def strum(notes, dur, up=False, mute=False):
    """7 ms per string, downstrokes low to high, upstrokes reversed and lighter. Muted = 30 ms dead scratch."""
    order = notes[::-1] if up else notes
    n = int((dur + 0.1) * SR)
    x = np.zeros(n)
    for k, m in enumerate(order):
        i = int(k * 0.007 * SR)
        v = ks(m, 0.03 if mute else dur, 0.95 if mute else 0.997, 0.3 if mute else 0.4)
        x[i:i + len(v)] += v[: n - i] * (0.8 if up else 1.0)
    return tail(lp(bp(x, 110, 3500), 2400, 2) * 1.2 / len(notes))


def gtr_oct(m, dur, scoop=None, low=0.28):
    """Clean jazz-guitar octave (Wes/Benson style): plucked band-limited saw on m-12 and m."""
    n = int((dur + 0.3) * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for mm, g in ((m - 12, low), (m, 1.0)):  # low octave light, so the ear and tracker hear the top
        semis = np.full(n, float(mm))
        if scoop is not None:
            semis += (scoop - m) * np.exp(-t / 0.035)  # ~100 ms slide, heard as D#5 into E5
        ph = 2 * np.pi * np.cumsum(440 * 2 ** ((semis - 69) / 12)) / SR
        for k in range(1, 9):
            x += g * np.sin(k * ph) / k * 0.55 ** (k - 1) * np.exp(-t * (k - 1) * 3)
    e = env(n, 0.012, 0.35)
    rel = t > dur
    e[rel] *= np.exp(-(t[rel] - dur) / 0.02)  # short release so repeated notes stay separate
    return tail(bp(x * e, 250, 2200), 0.02)


def lead(m, dur, scoop=None):
    """Smooth R&B lead: two slightly detuned voices, soft attack, slow scoop, late vibrato,
    a filter that opens on the attack and darkens as the note holds. Returns (main, detuned)."""
    n = int((dur + 0.25) * SR)
    t = np.arange(n) / SR
    semis = np.full(n, float(m))
    if scoop is not None:
        semis += (scoop - m) * np.exp(-t / 0.05)  # ~150 ms glide, one bend reads as one note
    if dur >= 4 * S16 * 0.9:
        depth = 0.12 if dur >= 6 * S16 * 0.9 else 0.0  # audible on long and held notes
        semis += np.clip((t - 0.28) / 0.25, 0, 1) * depth * np.sin(2 * np.pi * 4.8 * t)
    e = np.minimum(1, t / 0.045) * np.exp(-t / 2.0)  # holds its level through the long notes
    rel = t > dur
    e[rel] *= np.exp(-(t[rel] - dur) / 0.045)
    w = np.exp(-t / 0.18)  # a little brighter at the onset, darker as it holds
    outs = []
    for cents in (0.0, 6.0):
        f = 440 * 2 ** ((semis + cents / 100 - 69) / 12)
        ph = 2 * np.pi * np.cumsum(f) / SR
        x = (0.8 * np.sin(ph) + 0.28 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)
             + 0.04 * np.sin(4 * ph)) * e
        outs.append(tail(w * lp(x, 2800) + (1 - w) * lp(x, 1900), 0.02))
    return outs[0], outs[1]


def put_lead(m, dur, t, g, scoop=None, bus='lead'):
    a, b2 = lead(m, dur, scoop)
    put(a, t, g, -0.05, bus=bus)
    put(b2, t, g * 0.15, 0.25, bus=bus)


# ---- harmony -----------------------------------------------------------
# Open voicings, no F#/G semitone in the same octave.
EM9 = ([55, 62, 66, 71], 40, 'm')     # G3 D4 F#4 B4 over E
A13 = ([55, 61, 66, 71], 45, 'dom')   # G3 C#4 F#4 B4 over A
CM9 = ([52, 59, 62, 67], 48, 'maj')   # E3 B3 D4 G4 over C
B7 = ([51, 57, 63, 67], 47, 'dom')    # D#3 A3 D#4 G4 (b13) over B
BM11 = ([57, 62, 64, 69], 47, 'm')    # A3 D4 E4 A4 over B
AM9 = ([55, 60, 64, 71], 45, 'm')     # G3 C4 E4 B4 over A
D13 = ([54, 60, 64, 71], 50, 'dom')   # F#3 C4 E4 B4 over D
GM9 = ([54, 57, 62, 69], 43, 'maj')   # F#3 A3 D4 A4 over G
CHORUS_CH = [EM9, A13, CM9, BM11]     # line over Em9-A13, answer over Cmaj9-Bm11 (E5 D5 E5 B4 sits inside Bm11)
# 38 bars at BAR = 2.449 s. Chapters: docs 0, star 8, pin 14, board 18, slack 24 (58.8 s), theme 31 (75.9 s).
# Choruses start on bars 2, 10, 18 and 31; everything else is a calmer verse, pin is the breakdown.
SONG = ([CM9, B7] + CHORUS_CH + [AM9, D13, GM9, B7] + CHORUS_CH        # 0-13: intro, chorus 1, verse, chorus 2
        + [EM9, A13, CM9, B7] + CHORUS_CH + [AM9, B7]                    # 14-23: pin, chorus 3, verse
        + [CM9, CM9, BM11, BM11, AM9, AM9, B7] + CHORUS_CH + [A13, EM9, EM9])  # 24-37: slack, chorus 4, outro, ring
CH_STARTS = (2, 10, 18, 31)
CHORUS = {a + k for a in CH_STARTS for k in range(4)}
# guitar shells, top note at F#4 or below so they stay under the hook
GV = {id(EM9[0]): [52, 55, 62, 66], id(A13[0]): [55, 61, 66], id(CM9[0]): [48, 52, 59, 62],
      id(B7[0]): [47, 51, 57, 62], id(BM11[0]): [57, 62, 64], id(AM9[0]): [55, 60, 64],
      id(D13[0]): [48, 54, 59], id(GM9[0]): [47, 54, 57, 62]}
# guitar comp, (16th, velocity, muted). Max 6 events a bar, never straight 16ths.
GTR_CHORUS = [(2, 0.4, 1), (5, 0.4, 1), (9, 0.4, 1), (13, 0.4, 1), (14, 0.8, 0)]  # 0, 6-11 and 15 left to the hook left to the hook
GTR_VERSE = [(0, 0.6, 0), (3, 0.2, 1), (6, 0.5, 0), (10, 0.45, 0), (14, 0.55, 0)]
OPEN_LEN = {0: 2, 6: 2, 10: 2, 14: 2.5}


def section(b):
    for end, name in ((2, 'intro'), (8, 'docs'), (14, 'star'), (18, 'pin'), (24, 'board'),
                      (31, 'slack'), (36, 'theme'), (37, 'outro')):
        if b < end:
            return name
    return 'end'


def part(b):
    sec = section(b)
    if sec in ('intro', 'pin', 'outro', 'end'):
        return sec
    return 'chorus' if b in CHORUS else 'verse'


def ghost_fill(b):
    for s in (12, 13, 14, 15):
        put(snare(True), t16(b, s) + 0.010, 0.05 + 0.015 * (s - 12), 0.1, bus='snr', human=True)


bars = int(np.ceil(total / BAR))
OFS = rng.uniform(-0.003, 0.003, (bars + 1, 16))  # one timing offset per 16th, shared by kick and bass
for b in range(bars):
    chord, root, kind = SONG[min(b, len(SONG) - 1)]
    nxt = SONG[min(b + 1, len(SONG) - 1)]
    nxt_root = nxt[1]
    sec, pt = section(b), part(b)
    if pt == 'end':
        continue
    # ---- drums: verses keep quarter-ish time, choruses add 8th hats, the snare and a kick on 7
    if pt == 'chorus':
        soft = b < 6  # chorus 1 opens the track: cross-stick and lighter hats
        for s in ((6, 14) if soft else (2, 6, 10, 14)):
            put(hat(), t16(b, s), 0.18 * (1.0 if s in (6, 14) else 0.5) * (0.8 if soft else 1.0), 0.4, human=True)
        for s, g in (((0, 0.42), (10, 0.30)) if soft else ((0, 0.5), (7, 0.18), (10, 0.38))):
            put(kick(), t16(b, s), g, bus='dry', human=float(OFS[b, s]))
            KICKS.append(t16(b, s))
        for s in (4, 12):
            if soft:
                put(rim(), t16(b, s) + 0.010, 0.18, -0.1, bus='snr', human=True)
            else:
                put(snare(), t16(b, s) + 0.010, 0.30, bus='snr', human=True)
    elif pt == 'verse':
        for s in (6, 14):
            put(hat(), t16(b, s), 0.15, 0.4, human=True)
        for s, g in ((0, 0.46), (10, 0.34)):
            put(kick(), t16(b, s), g, bus='dry', human=float(OFS[b, s]))
            KICKS.append(t16(b, s))
        for s in (12,):  # one rim a bar: a second tick on 2 read like a UI click
            put(rim(), t16(b, s) + 0.010, 0.2, -0.1, bus='snr', human=True)
        if b in (9, 30):  # build into chorus 2 and chorus 4
            ghost_fill(b)
    elif pt == 'outro':
        put(kick(), t16(b, 0), 0.4, bus='dry', human=True)
        KICKS.append(t16(b, 0))
    elif sec == 'pin':
        put(kick(), t16(b, 0), 0.5, bus='dry', human=True)
        KICKS.append(t16(b, 0))
        put(rim(), t16(b, 12) + 0.010, 0.2, -0.1, bus='snr', human=True)
        if b == 17:
            ghost_fill(b)
    elif b == 1:  # intro pickup into chorus 1
        for s in (14, 15):
            put(snare(True), t16(b, s) + 0.010, 0.06, 0.1, bus='snr', human=True)
    # ---- bass
    if pt in ('chorus', 'verse'):
        iv7 = 4 if kind == 'maj' else 10
        if pt == 'chorus':  # syncopated, no octave pop under 'your'
            pat = [(0, 0, 3), (6, 0, 1), (7, iv7, 1), (10, 7, 2)]
        else:
            pat = [(0, 0, 6), (10, 7, 4)]
        end_ch = section(b + 1) != sec
        pickup = (b + 1) in CHORUS and pt == 'verse' and not end_ch
        if pickup:  # walk into the chorus root
            lead_in = 12 if nxt_root == root else nxt_root - root - 1
            pat = [(0, 0, 6), (10, 7, 1), (12, 9 if kind == 'maj' else 10, 1), (14, lead_in, 1)]
        for s, iv, ln in pat:
            if iv == 7 and root + 7 > 52:
                iv = -5  # 5th below for the high roots (C, B): keeps the bass out of the lead's register
            g = {10: 0.30, 12: 0.25, 14: 0.265}.get(s, 0.335) if pickup else (0.28 if b < 6 else 0.335)
            put(bass(root + iv, ln * S16 * 0.9), t16(b, s), g, bus='bass', human=float(OFS[b, s]))
        if pt == 'chorus':
            put(bass(root, 0.025), t16(b, 13), 0.06, bus='bass')  # muted ghost
        if end_ch and nxt_root != root and not pickup:  # approach a half step under the next chapter's root
            put(bass(nxt_root - 1, S16 * 0.8), t16(b, 15), 0.18, bus='bass', human=True)
    elif pt == 'outro':
        put(bass(root, BAR * 0.9), t16(b, 0), 0.19, bus='bass')
    elif sec == 'pin':  # root on 1, 5th on 16th 10: a floor with a pulse
        for s, iv, ln in [(0, 0, 3), (10, 7 if root + 7 <= 52 else -5, 2)]:
            put(bass(root + iv, ln * S16 * 0.9), t16(b, s), 0.26, bus='bass', human=float(OFS[b, s]))
    elif b == 0:
        put(bass(root, BAR * 0.9), t16(b, 0), 0.23, bus='bass')
    elif b == 1:
        for s, iv, ln in [(0, 0, 3), (10, 7, 2)]:
            put(bass(root + iv, ln * S16 * 0.9), t16(b, s), 0.25, bus='bass')
    # ---- rhodes: intro and pin as before, otherwise a soft held pad (the guitar owns the rhythm)
    if sec == 'intro':  # held chord from the first sample, then the anticipation stab
        put(chord_rhodes(chord, (BAR if b == 0 else 3 * BEAT) * 0.95, 0.45), t16(b, 0), 0.46, bus='rhodes')
        put(chord_rhodes(nxt[0] if b == 1 else chord, S16 * 2.5, 0.4), t16(b, 14) - 0.004, 0.34, -0.15, bus='rhodes')
    elif sec == 'pin':  # held chord plus a soft re-strike so the breakdown never goes hollow
        put(chord_rhodes(chord, BAR * 0.95, 0.5), t16(b, 0), 0.34, -0.15, bus='rhodes')
        put(chord_rhodes(chord[1:], BEAT * 1.8, 0.35), t16(b, 8), 0.26, 0.15, bus='rhodes', human=True)
    elif pt == 'chorus' or b == 27:  # no pad: the comp carries choruses; bar 27 is cleared for the callback
        pass
    else:
        put(chord_rhodes(chord[:-1], BAR * 0.95, 0.35), t16(b, 0) + 0.004, 0.24, -0.15, bus='rhodes')  # holds the floor under the clicks
    # ---- clean hollow-body guitar comp
    if pt in ('chorus', 'verse'):
        pat, gg = (GTR_CHORUS, 0.52) if pt == 'chorus' else (GTR_VERSE, 0.50 if sec != 'slack' else 0.48)
        if b == 27:  # leave 16ths 6-12 to the callback
            pat, gg = [(0, 0.6, 0), (3, 0.2, 1), (14, 0.55, 0)], 0.36
        pushed_in = b > 0 and SONG[b - 1][0] is not chord and part(b - 1) in ('chorus', 'verse')
        for s, v, mu in pat:
            ch = chord
            if s == 14 and not mu and nxt[0] is not chord and part(b + 1) in ('chorus', 'verse'):
                ch = nxt[0]  # push the change onto the 'and of 4'
            if s == 0 and pushed_in:
                v *= 0.5  # already struck on the last 14
            dur = S16 * (0.3 if mu else OPEN_LEN.get(s, 1) * 0.9)
            put(strum(GV[id(ch)], dur, up=bool(s % 2), mute=bool(mu)), t16(b, s) + 0.004, gg * v, -0.6,
                bus='gtr', human=True)
    elif sec == 'pin':  # the breakdown keeps the guitar: one held strum and a muted upstroke a bar
        put(strum(GV[id(chord)], BEAT * 1.6), t16(b, 0) + 0.004, 0.22, -0.6, bus='gtr', human=True)
        put(strum(GV[id(chord)], 0.03, up=True, mute=True), t16(b, 11) + 0.004, 0.10, -0.6, bus='gtr', human=True)
    elif pt == 'outro':
        put(chord_rhodes(chord, BAR * 0.95, 0.4), t16(b, 0), 0.24, -0.15, bus='rhodes')
        put(strum(GV[id(chord)], BEAT * 1.5), t16(b, 0) + 0.004, 0.22, -0.45, bus='gtr')
        put(chord_rhodes(chord[1:], BEAT * 0.9, 0.3), t16(b, 12), 0.2, 0.15, bus='rhodes')  # re-strike holds the floor

# ---- the chorus hook, in E (placeholder: replace with a melody you own) ---------------------
# (16th in the 2-bar phrase, MIDI note, length in 16ths, scoop-from note or None, accent).
# Short notes before a long one leave a breath; notes sit ~10 ms behind the beat.
MOTIF = [(0, 71, 2, None, 0.9), (2, 76, 4, None, 1.05), (6, 79, 3, None, 1.0), (9, 78, 3, 77, 1.0),
         (12, 76, 4, None, 0.9), (16, 74, 3, None, 0.9), (19, 76, 3, None, 0.95), (22, 71, 6, None, 0.9)]
LEAD_G = 0.125
GTR_G = 0.17
# Same notes, four colours: chorus 1 lead alone (soft); choruses 2 and 3 the guitar octaves call and the lead
# answers with octaves under it; chorus 4 lead plus octaves both times.
# The last answer ends on the root (E5) so the song resolves.
PLAN = {2: (('lead',), ('lead',)), 10: (('gtr',), ('lead', 'gtr')), 18: (('gtr',), ('lead', 'gtr')),
        31: (('lead', 'gtr'), ('lead', 'gtr'))}


def play(b, mot, voices, lg, og):
    for s, m, ln, sc, acc in mot:
        tt = t16(b, s) + 0.010 + rng.uniform(-0.002, 0.002)
        if 'lead' in voices:
            put_lead(m, ln * S16 * 0.95, tt, lg * acc, sc,
                     bus='lead' if s == mot[-1][0] else 'leadnd')  # only the phrase-end note echoes, into the rest
        if 'gtr' in voices and not ('lead' in voices and m == 74):  # the lead owns the D5 alone
            solo = 'lead' not in voices  # carrying the line alone: thin low octave so the top reads
            put(gtr_oct(m, ln * S16 * 0.95, sc if (sc is not None and s in (6, 22)) else None, 0.12 if solo else 0.28),
                tt - 0.004,
                og * acc, 0.6,
                bus='oct' if 'lead' not in voices else 'main')


for a, (v1, v2) in PLAN.items():
    for b, voices in ((a, v1), (a + 2, v2)):
        mot = MOTIF
        if b == a + 2 and a == 31:
            mot = MOTIF[:-1] + [(26, 76, 6, None, 0.9)]  # last answer resolves to E5
        elif b == a + 2 and a in (10, 18):
            mot = MOTIF[:-1] + [(26, 71, 3, None, 0.9), (29, 74, 2, None, 0.7)]  # D5 pickup, so the answer varies
        solo = 'lead' not in voices
        play(b, mot, voices, LEAD_G * (0.85 if a == 2 else 1.0), GTR_G * (1.25 if solo else 0.5))
# quiet-chapter callback: a soft fragment of the hook over Bm11, so the hook does not vanish for 22 s
play(27, [(0, 76, 3, None, 0.9), (3, 74, 3, None, 0.8), (6, 76, 4, 75, 1.0), (10, 71, 5, None, 0.85)],
     ('lead',), LEAD_G * 1.0, 0)

# ---- ending: bar 37, one Em9 left to ring with a guitar E4 ----------------------------
tend = 37 * BAR
put(chord_rhodes(EM9[0], 3.0, 0.5), tend, 0.30, bus='rhodes')
put(strum(GV[id(EM9[0])], 2.6), tend + 0.004, 0.22, -0.45, bus='gtr')
put(ks(64, 2.8, 0.998), tend + 0.06, 0.12, 0.25, bus='gtr')
put(bass(40, 2.0), tend, 0.19, bus='bass')
KICKS.append(tend)
put(kick(), tend, 0.35, bus='dry')


# ---- bus: duck bass under kick, room reverb on the non-low parts, delay on the lead, fades ----
def ir(seed):
    """Room: 18 ms pre-delay, a few early reflections, then a tail that darkens as it decays."""
    r = np.random.default_rng(seed)
    n = int(1.8 * SR)
    pre = int(0.018 * SR)
    t = np.arange(n - pre) / SR
    nz = r.standard_normal(n - pre) * np.exp(-t / 0.3) * 1.1  # warmer room, about 2 s to -60 dB
    w = np.clip(1 - t / 0.35, 0, 1)
    tl = (w * lp(nz, 5000) + (1 - w) * lp(nz, 2500)) * 0.012
    h = np.zeros(n)
    h[pre:] = tl
    refl = (0.011, 0.017, 0.023, 0.031) if seed == 1 else (0.013, 0.019, 0.027, 0.037)
    for d, g in zip(refl, (0.12, 0.085, 0.06, 0.045)):
        h[int(d * SR)] += g
    h[-int(0.25 * SR):] *= np.linspace(1, 0, int(0.25 * SR))
    return h


def hall(seed):
    """Melody hall: 35 ms pre-delay, smooth dark tail (~3.5 s to -60 dB) so the hook floats behind the band."""
    r = np.random.default_rng(seed + 10)
    n = int(3.0 * SR)
    pre = int(0.035 * SR)
    tt = np.arange(n - pre) / SR
    nz = r.standard_normal(n - pre) * np.exp(-tt / 0.5) * np.minimum(1, tt / 0.03)
    w = np.clip(1 - tt / 0.8, 0, 1)
    h = np.zeros(n)
    h[pre:] = (w * lp(nz, 4000) + (1 - w) * lp(nz, 1800)) * 0.006
    h[-int(0.3 * SR):] *= np.linspace(1, 0, int(0.3 * SR))
    return h


t = np.arange(N) / SR
duck = np.ones(N)
for k in KICKS:
    i = int(k * SR)
    j = min(N, i + int(0.3 * SR))
    duck[i:j] = np.minimum(duck[i:j], 1 - 0.28 * np.exp(-(t[i:j] - k) / 0.05))
BUS['bass'] *= duck

rh = hp(BUS['rhodes'], 200)
rh = rh - 0.45 * bp(rh, 260, 520, 1)  # about -4 dB bell cut on the boxy 250-500 Hz
hd = int(0.011 * SR)  # mono-safe width: 11 ms Haas copy of the Rhodes mid into the side
mid_d = np.zeros(N)
mid_d[hd:] = hp(rh.mean(0), 300)[:-hd]
rh = rh + 0.7 * np.stack([mid_d, -mid_d])
gt = BUS['gtr'] - 0.35 * bp(BUS['gtr'], 450, 1000, 1)  # the guitar's boxy 2nd/3rd harmonics, not its bite
# the hook sits on top: guitar and keys dip up to 3 dB while the lead sounds (fast attack, 120 ms release)
_lv = np.abs(BUS['lead'] + BUS['leadnd'] + BUS['oct']).max(0)
_hop = 441
_blk = np.pad(_lv, (0, -len(_lv) % _hop)).reshape(-1, _hop).max(1)
_blk = _blk / (_blk.max() + 1e-9)
_rel = np.exp(-_hop / SR / 0.12)
for _k in range(1, len(_blk)):
    _blk[_k] = max(_blk[_k], _blk[_k - 1] * _rel)
lead_duck = 1 - 0.16 * np.clip(_blk * 3, 0, 1)  # -1.5 dB: a gentler dip now the hook is quieter
lead_duck = np.interp(np.arange(N), np.arange(len(_blk)) * _hop, lead_duck)
gt = gt * lead_duck
rh = rh * lead_duck
# melody tone: darker top (2nd-order cut from 2 kHz) and a warm low boost (~+4 dB under 450 Hz)
ld = BUS['lead'] + BUS['leadnd'] + BUS['oct']
ld = lp(ld, 2000, 2)
ld = ld + 0.6 * lp(ld, 450, 1)
ld = ld * MEL_G
# delay wash: quarter-note echoes from the whole melody, three repeats ping-ponging, each darker
dl = int(4 * S16 * SR)
dly = np.zeros_like(ld)
tap = ld
for g in (DLY_G, DLY_G * 0.55, DLY_G * 0.3):
    tap = np.concatenate([np.zeros((2, dl)), tap[::-1, :-dl]], axis=1)
    dly += g * tap
dly = lp(hp(dly, 300), 1600)
mel_in = ld + 0.8 * dly
mel_wet = np.stack([hp(fftconvolve(mel_in[c], hall(c))[:N], 200) for c in (0, 1)]) * HALL_SEND
# band tone: take the top off each part (hats/shakers, snare, keys, guitar, bass, kick)
mn = lp(BUS['main'], 6500, 2)
sn = lp(BUS['snr'], 3800, 2)
rh = lp(rh, 4200, 2)
gt = lp(gt, 3400, 2) * GTR_BED_G
bs = lp(BUS['bass'], 1800, 2) * BASS_G
kk = lp(BUS['dry'], 3000, 2)
dry_top = mn + sn + rh + gt + ld + dly
send = 0.55 * mn + 0.7 * sn + 0.65 * rh + 0.45 * gt + 0.12 * bs + 0.08 * kk + 0.3 * dly
wet = np.stack([hp(fftconvolve(send[c], ir(c + 1))[:N], 250) for c in (0, 1)])
mix = dry_top + wet + mel_wet + kk + bs
if os.environ.get('MEL_REPORT'):
    _m = ld + dly + mel_wet
    _rest = mix - _m
    _db = lambda a: 10 * np.log10(np.mean(a ** 2) + 1e-20)
    print(f'MELODY  dry {_db(ld + dly) - _db(_rest):.1f} dB, wet {_db(mel_wet) - _db(_rest):.1f} dB, total {_db(_m) - _db(_rest):.1f} dB vs band')
mix = lp(hp(mix, 35), 12000, 1)
mix = mix + 0.1 * hp(mix, 6000, 1)  # a touch of air above 6 kHz
mix = mix + PRESENCE * bp(mix, 900, 2400, 1)
mix = mix - 0.35 * bp(mix, 300, 900, 1)  # gentle dip in the boxy low mids
mix = mix - 0.2 * bp(mix, 550, 1100, 1)  # the nasal 500-1000 Hz honk
mix = mix - 0.3 * bp(mix, 700, 1800, 1)  # and the boxy 'elevator' midrange
mix /= np.max(np.abs(mix)) + 1e-9
mix = np.tanh(0.9 * mix) / np.tanh(0.9)
fin = np.sin(0.5 * np.pi * np.clip(t / 0.8, 0, 1))
fout = np.cos(0.5 * np.pi * np.clip((t - (total - 1.5)) / 1.5, 0, 1))
mix *= fin * fout

from scipy.io import wavfile
wavfile.write(f'{out}/music.wav', SR, (mix.T * 0.8 * 32767).astype(np.int16))

# soft click: wooden tap with a B5 body, two transients (press + release)
n = int(0.1 * SR)
c = np.zeros(n)
for at, g in ((0.0, 1.0), (0.045, 0.3)):
    m = int(0.04 * SR)
    tt = np.arange(m) / SR
    burst = bp(rng.standard_normal(m), 700, 2800) * env(m, 0.0015, 0.0035)
    burst += 0.7 * np.sin(2 * np.pi * 988 * tt) * env(m, 0.001, 0.009)
    i = int(at * SR)
    c[i:i + m] += g * tail(burst, 0.01)
c = lp(c, 3500)
c /= np.max(np.abs(c))
wavfile.write(f'{out}/click.wav', SR, (c * 0.9 * 32767).astype(np.int16))
print('ok', total, bars)
