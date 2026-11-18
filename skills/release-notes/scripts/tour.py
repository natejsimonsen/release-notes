"""Load tour.json: chapter boundaries on the tour timeline, global click times, hook shape, audio references.

Chapter lengths come from each chapter's "duration" if set, else from ffprobe on its clip (paths relative to tour.json).
"""
import json, os, subprocess

DEFAULT_GOOD = ['smooth funk background music with clean jazz guitar', 'laid-back R&B funk band groove',
                'relaxed instrumental background music for a product demo video', 'catchy jazzy funk guitar hook']
DEFAULT_BAD = ['annoying repetitive music', 'cheesy elevator music', 'harsh noisy distorted audio',
               '8-bit video game chiptune', 'cheap MIDI ringtone', 'boring static drone']


def _dur(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                         capture_output=True, text=True, check=True).stdout
    return float(out)


def load(path):
    t = json.load(open(path))
    base = os.path.dirname(os.path.abspath(path))
    chapters, g, clicks = [], 0.0, []
    for c in t['chapters']:
        d = float(c['duration']) if 'duration' in c else _dur(os.path.join(base, c['clip']))
        chapters.append({'key': c['key'], 'title': c.get('title', c['key']), 'start': round(g, 3), 'end': round(g + d, 3)})
        clicks += [round(g + x, 3) for x in c.get('clicks', [])]
        g += d
    audio = t.get('audio', {})
    ref = audio.get('reference_wav')
    return {
        'duration': round(g, 3),
        'chapters': chapters,
        # (name, start) pairs plus a terminal ('end', total), the shape the analysis tools iterate over
        'bounds': [(c['key'], c['start']) for c in chapters] + [('end', round(g, 3))],
        'clicks': clicks,
        'motif_intervals': tuple(audio.get('motif_intervals', [-2, 0, -5])),
        'motif_name': audio.get('motif_name', 'hook'),
        'reference_wav': os.path.join(base, ref) if ref else None,
        'clap_good': audio.get('clap_good', DEFAULT_GOOD),
        'clap_bad': audio.get('clap_bad', DEFAULT_BAD),
    }
