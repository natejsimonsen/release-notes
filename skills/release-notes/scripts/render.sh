#!/bin/bash
# Usage: render.sh <bed.py> <out_dir> <tour.json>
# Renders the bed for the tour's length, normalizes to -20 LUFS (MP3), mixes the click ticks in at their
# real times (preview_mix.wav), then prints analyze.py's measurements. Set PY to pick the Python.
set -euo pipefail
BED="$1"; OUT="$2"; TOUR="$3"; PY="${PY:-python3}"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
LEN=$("$PY" -c "import sys; sys.path.insert(0, '$HERE'); import tour; print(tour.load('$TOUR')['duration'])")
"$PY" "$BED" "$LEN" "$OUT" >/dev/null
ffmpeg -v error -y -i "$OUT/music.wav" -af "loudnorm=I=-20:TP=-2:LRA=7:linear=true" -ar 44100 -c:a libmp3lame -b:a 128k "$OUT/music.mp3"
"$PY" "$HERE/mix.py" "$OUT" "$BED" "$TOUR"
"$PY" "$HERE/analyze.py" "$OUT" "$TOUR" 2>/dev/null
