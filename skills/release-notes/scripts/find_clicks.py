"""Find click-ring onsets in screen-recorded clips; write clicks.json and a review sheet of crops.

Usage: python find_clicks.py <out_dir> <clip.mp4> [clip.mp4 ...]
Looks for the green ring record.mjs draws on each mousedown (#3ddc84): a small, newly green blob.
Always Read the review sheet: rings on green buttons are missed (add those by hand from frames), and
toggle animations can read as rings (drop those). Times are in seconds from the clip start.
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

W, H = 960, 600
outdir, paths = sys.argv[1], sys.argv[2:]
os.makedirs(outdir, exist_ok=True)
clips = [os.path.splitext(os.path.basename(p))[0] for p in paths]
result, crops = {}, []
for name, path in zip(clips, paths):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-vf', f'scale={W}:{H}',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    fi = f.astype(np.int16)
    green = (fi[..., 1] > 150) & (fi[..., 1] - fi[..., 0] > 70) & (fi[..., 1] - fi[..., 2] > 30)
    events = []
    for i in range(1, len(f)):
        new = green[i] & ~green[max(0, i - 6):i].any(axis=0)
        n = int(new.sum())
        if not 15 < n < 600:
            continue
        ys, xs = np.nonzero(new)
        x, y = int(np.median(xs)), int(np.median(ys))
        # ring: compact blob, roughly 10-30 px across at this scale
        if xs.max() - xs.min() > 60 or ys.max() - ys.min() > 60:
            continue
        if events and i / 30 - events[-1]['last'] < 0.5 and abs(x - events[-1]['x']) < 30 and abs(y - events[-1]['y']) < 30:
            events[-1]['last'] = i / 30
            continue
        events.append({'t': round(i / 30 - 1 / 30, 3), 'x': x, 'y': y, 'last': i / 30, 'frame': i})
    result[name] = events
    for e in events:
        im = Image.fromarray(f[min(len(f) - 1, e['frame'] + 2)])
        c = im.crop((e['x'] - 60, e['y'] - 40, e['x'] + 60, e['y'] + 40)).resize((240, 160))
        ImageDraw.Draw(c).text((4, 4), f"{name} {e['t']:.2f}", fill=(255, 255, 0))
        crops.append(c)
cols = 6
sheet = Image.new('RGB', (cols * 240, ((len(crops) + cols - 1) // cols) * 160))
for k, c in enumerate(crops):
    sheet.paste(c, ((k % cols) * 240, (k // cols) * 160))
sheet.save(f'{outdir}/clicks_sheet.png')
json.dump({k: [e['t'] for e in v] for k, v in result.items()}, open(f'{outdir}/clicks.json', 'w'), indent=1)
print(json.dumps({k: [e['t'] for e in v] for k, v in result.items()}))
