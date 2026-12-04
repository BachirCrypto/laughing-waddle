#!/bin/bash
# Renders the video in 5-second segments with J parallel workers (default 3); finished segments are skipped on restart.
cd "$(dirname "$0")"
OUT=../rendu/segments; mkdir -p $OUT
N=1800; STEP=150; J=${J:-3}
worker() {
  local k=$1 i=0
  for ((f=0; f<N; f+=STEP)); do
    if (( i % J == k )); then
      seg=$(printf "%s/seg_%04d.mp4" $OUT $f)
      [ -f "$seg" ] || node render.js video "$seg" 4 30 $f $((f+STEP)) > $OUT/log_$k.txt 2>&1 || echo "SEGMENT FAILED $f"
    fi
    i=$((i+1))
  done
}
for ((k=0; k<J; k++)); do worker $k & done
wait
ls $OUT/seg_*.mp4 | sed 's|.*/|file |' > $OUT/list.txt
ffmpeg -y -v error -f concat -safe 0 -i $OUT/list.txt -c copy ../rendu/video_sans_son.mp4 && echo "ALL DONE"
