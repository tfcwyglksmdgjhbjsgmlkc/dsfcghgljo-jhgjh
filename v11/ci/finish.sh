#!/bin/bash
# usage: finish.sh WORK FPS OUTDIR
# Glitch check, sound mix (voices + sound effects, no music), full HD MP4, 720x1280 phone copy, contact sheet and voice zip.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
WORK=$1; FPS=$2; OUT=$3; mkdir -p "$OUT"
python3 "$HERE/ci/check_frames.py" "$WORK/post" "$WORK/timeline.json" "$FPS"
python3 "$HERE/scripts/audio11.py" "$WORK/timeline.json" "$WORK/voices" mp3 "$WORK/mix.wav"   # voices + sound effects, no music
retry() { for i in 1 2 3; do "$@" && return 0; echo "ffmpeg attempt $i failed"; sleep 5; done; return 1; }
FULL="$OUT/v11-fullhd.mp4"; PHONE="$OUT/v11-phone.mp4"
retry ffmpeg -v error -y -framerate "$FPS" -i "$WORK/post/%05d.jpg" -i "$WORK/mix.wav" \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest -movflags +faststart "$FULL"
retry ffmpeg -v error -y -i "$FULL" -vf scale=720:1280:flags=lanczos -c:v libx264 -preset slow -b:v 2600k -maxrate 3200k -bufsize 5200k -pass 1 -passlogfile /tmp/p11 -an -f mp4 /dev/null
retry ffmpeg -v error -y -i "$FULL" -vf scale=720:1280:flags=lanczos -c:v libx264 -preset slow -b:v 2600k -maxrate 3200k -bufsize 5200k -pass 2 -passlogfile /tmp/p11 -c:a aac -b:a 160k -movflags +faststart "$PHONE"
python3 "$HERE/ci/contact.py" "$WORK/post" "$FPS" "$OUT/contact-sheet.jpg"
(cd "$WORK/voices" && zip -q "$OUT/voices-mp3.zip" *.mp3)
for f in "$FULL" "$PHONE"; do ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height -of compact "$f"; done
ls -la "$OUT"
