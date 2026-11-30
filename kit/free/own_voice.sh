#!/bin/bash
# own_voice.sh - use the user's own recorded narration (free): tidy it, then measure the timing of every word against script.txt.
# usage (inside the job folder):  bash own_voice.sh <recording: mp3, m4a, wav, ogg, opus, ...> [target_seconds]
# Steps: vo_prep.py (shorten long pauses, speed up by at most 1.10x only if target_seconds is given, loudness -14 LUFS) -> vo_proc.wav
#        asr.py + align.py (faster-whisper, model "small", CPU) -> words.json  ->  vo_final.sh
# Needs: pip install faster-whisper; internet to huggingface.co (first run downloads the model, about 500 MB, then it is cached).
# The text always comes from script.txt: the recogniser only supplies times. Read the printed "diff" list: it shows words that were
# heard differently (a misread or skipped word in the recording). If whole lines are missing, record again.
set -e
cd "$(dirname "$0")"
[ -n "$1" ] && [ -f "$1" ] || { echo "usage: bash own_voice.sh <recording> [target_seconds]"; exit 1; }
PY=${PY:-python3}
LANG_CODE=$(grep -E '^LANG_CODE=' job.env | cut -d= -f2 | awk '{print $1}'); LANG_CODE=${LANG_CODE:-id}
export HF_HUB_DISABLE_XET=1        # plain HTTPS downloads: works behind proxies that only allow huggingface.co and its CDN
$PY vo_prep.py "${2:-100000}" "$1"
$PY asr.py vo_proc.wav asr_proc.json "$LANG_CODE"
$PY align.py "$LANG_CODE"
bash vo_final.sh
echo "OWN_VOICE_DONE: vo_proc.wav + words.json ready"
