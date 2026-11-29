#!/bin/bash
# render_cpu.sh - free render of a whole job on this machine's CPU (no GPU, no credits), then captions, encode and QA.
# usage (inside the job folder):  nohup bash render_cpu.sh > logs/cpu.log 2>&1 &        done marker: "CPU_DONE" in logs/cpu.log
# Renders at RX x RY (default 540x960, SPP 8, denoised): about 5 s per frame on 4 cores, so a 70 s video (2,100 frames) takes about 3 hours.
# Frames are scaled up to 1080x1920 when captions are burned in. Frames that already exist are skipped, so running it again resumes.
cd "$(dirname "$0")"
export PY=${PY:-python3} FR=${FR:-$PWD/frames} QA=${QA:-$PWD/qa} KIT_DEVICE=CPU PROCS=${PROCS:-1} SPP=${SPP:-8} RX=${RX:-540} RY=${RY:-960}
. ./job.sh
[ -f vo_final.wav ] || bash vo_final.sh
echo "CPU render: $FRAMES frames at ${RX}x${RY}, $SPP samples, $PROCS process(es); started $(date -u +%H:%M:%S) UTC"
bash render.sh
sleep 5; while pgrep -f "${PAT}anim" > /dev/null; do sleep 20; echo "frames $(ls $FR | wc -l) / $FRAMES  $(date -u +%H:%M:%S)"; done
[ "$(ls $FR | wc -l)" -ge "$FRAMES" ] || { echo "CPU_FAILED: only $(ls $FR | wc -l) of $FRAMES frames; see logs/render_0.log"; exit 1; }
echo "RENDER_DONE $(date -u +%H:%M:%S)"
$PY captions.py video $FR vo_final.wav $OUT > logs/post_video.log 2>&1 &
$PY captions.py clean $FR $CLEAN > logs/post_clean.log 2>&1 &
nice -n 5 $PY scan.py $FR $QA/scan $FRAMES $PROCS > logs/scan_final.log 2>&1 &
wait; tail -1 logs/post_video.log; tail -1 logs/post_clean.log
for f in $OUT $CLEAN; do ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames:format=duration -of compact=p=0:nk=0 $f | tr '\n' ' '; echo; done
ffmpeg -hide_banner -nostats -i $OUT -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | tail -1
mkdir -p $QA; $PY qa_final.py $OUT $QA/final && ls $QA/final_*.jpg
tail -3 logs/scan_final.log
echo "CPU_DONE $(date -u +%H:%M:%S)  ->  $PWD/$OUT"
