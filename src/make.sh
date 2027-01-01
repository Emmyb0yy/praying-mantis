#!/bin/bash
# make.sh   the whole film, start to finish. Stop it and run it again at any time: finished frames are kept.
#   PY=python3.13 bash src/make.sh
# First do a quick look: WIDTH=320 bash src/make.sh
set -e
cd "$(dirname "$0")"
PY=${PY:-python3.13}; WIDTH=${WIDTH:-1280}; SAMPLES=${SAMPLES:-6}; export PACE=1
export WORK=${WORK:-$(cd .. && pwd)/build}; F=$WORK/frames-$WIDTH; mkdir -p "$F"
SHOTS="egg hatch hunt molt adult arrive mate turn headless inside lay frost spring"

# 1. the far meadow, painted once for each season, then blurred like a close-up lens
for k in spring late autumn winter; do
  [ -f "$WORK/bg_${k}_7.exr" ] || { $PY plate.py $k; $PY blur.py $k; }
done
# 2. every frame of every shot
for s in $SHOTS; do $PY film.py $s $WIDTH $SAMPLES "$F" 0 -1 1; done
# 3. join the shots, add the captions
$PY assemble.py "$F" 1920 "$WORK/silent.mp4" 1 $PACE $SHOTS
# 4. the sound, then both together
$PY sound.py "$WORK/silent.mp4.json" "$WORK/sound.wav" notes $PACE
ffmpeg -v error -y -i "$WORK/silent.mp4" -i "$WORK/sound.wav" -map 0:v -map 1:a -af "volume=5.85dB,alimiter=limit=0.8:level=0" -c:v copy -c:a aac -b:a 256k -movflags +faststart "$WORK/one-year-mantis.mp4"
echo "done: $WORK/one-year-mantis.mp4"
