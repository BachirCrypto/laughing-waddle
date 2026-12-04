#!/bin/bash
# Renders the video in 5-second segments; finished segments are skipped on restart.
cd "$(dirname "$0")"
OUT=../rendu/segments; mkdir -p $OUT
N=900; STEP=150
for ((f=0; f<N; f+=STEP)); do
  seg=$(printf "%s/seg_%04d.mp4" $OUT $f)
  [ -f "$seg" ] && { echo "skip $seg"; continue; }
  node render.js video "$seg" 4 30 $f $((f+STEP)) || { echo "SEGMENT FAILED $f"; exit 1; }
done
ls $OUT/seg_*.mp4 | sed 's/^/file /; s|file ../rendu/segments/|file |' > $OUT/list.txt
ffmpeg -y -v error -f concat -safe 0 -i $OUT/list.txt -c copy ../rendu/video_sans_son.mp4 && echo "ALL DONE"
