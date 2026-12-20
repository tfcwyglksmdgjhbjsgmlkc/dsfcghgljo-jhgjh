#!/bin/bash
# usage: render_chunk.sh WORK IDX STEP FPS W H SPP BATCH
# Renders frames IDX, IDX+STEP, ... in fresh Blender processes of BATCH frames each (keeps RAM low),
# then adds captions and the film look to those frames.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
WORK=$1; IDX=$2; STEP=$3; FPS=$4; W=$5; H=$6; SPP=$7; BATCH=$8
mkdir -p "$WORK/frames" "$WORK/post"
fails=0
while :; do
  left=$(python3 - "$WORK" "$IDX" "$STEP" "$FPS" <<'PY'
import json, math, os, sys
w, i, s, fps = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
n = int(math.ceil(json.load(open(w + '/timeline.json'))['total'] * fps))
print(sum(1 for f in range(i, n, s) if not (os.path.exists(f'{w}/frames/{f:05d}.png') and os.path.exists(f'{w}/frames/{f:05d}.json'))))
PY
)
  echo "frames left in this chunk: $left"; [ "$left" = 0 ] && break
  if MAXF=$BATCH python3 "$HERE/scripts/render.py" -- "$WORK/scene.blend" "$WORK/timeline.json" "$WORK/frames" "$FPS" "$W" "$H" "$SPP" "$IDX" 999999 "$STEP" > "$WORK/render_batch.log" 2>&1; then
    grep -E '^done' "$WORK/render_batch.log" | tail -n 3 || true
  else
    fails=$((fails + 1)); tail -n 30 "$WORK/render_batch.log"; echo "Blender exited with an error ($fails)"
    [ $fails -ge 4 ] && exit 1
  fi
done
python3 "$HERE/scripts/post10.py" "$WORK/frames" "$WORK/timeline.json" "$HERE/voices/lines.json" "$HERE/data/Inter-Black.otf" "$WORK/post"
cp "$WORK"/frames/*.json "$WORK/post/"
ls "$WORK/post" | grep -c jpg
