---
name: video-3d-gratis
description: Free version of 3d-engineering-video. Makes a short vertical 3D explainer video (Blender code, free AI narration in Indonesian or English, word-by-word captions) with no Higgsfield and no credits; renders on the workspace CPU.
---

# Video 3D gratis (free 3D explainer video)

Same result as the `3d-engineering-video` skill (a 1080x1920, 30 fps MP4 with narration and word-by-word captions, plus a clean master without captions or sound), but with no paid service at all:

| Step | Paid skill | This skill |
|---|---|---|
| Voice | ElevenLabs through Higgsfield (credits) | `free_voice.py`: Microsoft Edge voices (edge-tts), else Google Translate voice (gTTS), else espeak-ng |
| Word timings | faster-whisper in the Higgsfield sandbox | come from the voice engine itself (edge-tts) or are shared out by syllables |
| Render | rented L40S GPU (credits) | Blender Cycles on this machine's CPU at 540x960, scaled up to 1080x1920 for the captions |
| Delivery | Higgsfield link | the MP4 file itself |

What it costs instead of credits: time. The CPU render takes about 3 to 5 seconds per frame on 4 cores, so a 60 to 75 second video (1,800 to 2,250 frames) takes about 2 to 3 hours, longer for heavy scenes. The free voices are clear but less expressive than ElevenLabs. Music and sound effects are not made.

Reply to the user in the language they write in, in plain words: they may be a beginner.

## 0. Set up the workspace

1. Install the kit (free branch of the user's fork) to `~/kit`:

   ```bash
   REPO=https://github.com/Fikri04maulana/3d-engineering-video-claude-skills
   [ -f ~/kit/free/free_voice.py ] || { rm -rf ~/3dv-repo ~/kit; git clone --depth 1 -b versi-gratis "$REPO" ~/3dv-repo && cp -r ~/3dv-repo/kit ~/kit; }
   cat ~/kit/VERSION
   ```
2. Tools: `python3 -c "import bpy, PIL, numpy; print(bpy.app.version_string)"` and `ffmpeg -version`. If `bpy` is missing: `pip install --break-system-packages bpy==5.3.0 pillow numpy` (needs Python 3.13, about 1 GB; if the system Python is not 3.13, make a venv with a 3.13 interpreter and use it as `PY`). Then `pip install edge-tts gTTS`. If the user will record their own voice: `pip install faster-whisper "av<16"` (newer `av` breaks faster-whisper 1.2). `bash ~/kit/selftest.sh` checks the render chain (3 to 10 minutes).
3. Check the voice: in a scratch folder, write a one-line `script.txt` (`S01|Halo, ini uji suara.`) and run `python3 ~/kit/free/free_voice.py`. It prints which engine worked. If edge and gtts both fail with a connection error, the workspace blocks those hosts: tell the user they can allow `speech.platform.bing.com` (and `translate.google.com`) in the network settings of their Claude workspace or environment, or accept the robotic offline voice (`apt install espeak-ng`). Do not continue on espeak without telling them how it sounds.
4. Read `~/kit/GUIDE.md` one section at a time when you reach the step it covers (sections 1, 2 and 4 apply as written; sections 3 and 5 are about the paid route). Example jobs are in `~/3dv-repo/examples/`.
5. Job folder: `mkdir -p ~/jobs/videoNN && cp ~/kit/job.env.example ~/jobs/videoNN/job.env`, fill in `NAME`, `SCENE`, `LANG_CODE`, `CAPTION_STYLE`, then `bash ~/kit/newjob.sh ~/jobs/videoNN`. `newjob.sh` also copies `free_voice.py` and `render_cpu.sh` into the job.

## 1. Script

Follow section 1 of the `3d-engineering-video` skill exactly (1A from a script, 1B from a reference video with the `reference-short-teardown` skill, or research a topic). In short: numbers written as words, one line per sentence-picture in `script.txt` as `S01|text`, facts checked with web search, a visual plan per line, your own sentences when working from someone else's video. Aim for 45 to 70 seconds: every second is about 30 more frames of CPU render.

## 2. Gate before the long render

No money is spent, but the render ties up the workspace for hours. Send one message with: the final script line by line, a short visual plan, the voice (engine and name), the estimated duration, and the estimated render time (frames x 4 seconds, as hours). Continue after the user agrees. If they said "just make it", go ahead and state the assumptions first in the report.

## 3. Voice and word timings (free)

In the job folder:

```bash
python3 free_voice.py                                  # auto: edge -> gtts -> espeak; Indonesian default voice id-ID-ArdiNeural
python3 free_voice.py --voice id-ID-GadisNeural        # female Indonesian voice
python3 free_voice.py --rate +15%                      # faster (edge only); -10% slower
bash vo_final.sh
```

It writes `vo_proc.wav` and `words.json` in the kit's format. Each script line is spoken separately and joined with a 0.28 s pause, so line starts are exact. With edge-tts, word times are real; with the other engines they are shared out by syllables inside each line, which is fine for captions but too rough to hang an exact visual cue on a word in the middle of a long line (cue on line starts instead). Check the printed duration against the plan; if it is much longer, propose cuts or `--rate`. Offer the user `vo_proc.wav` to listen to before the scene work if the voice is new to them. Once you start the scene, do not regenerate the voice: timings would change.

### Own voice (the user records the narration)

The most natural free option. Give the user the final `script.txt` as plain sentences to read, with these tips: a quiet room, phone 20 to 30 cm from the mouth, read every line exactly as written (numbers as words), a short pause between lines, and record again rather than fix a slip. Any common format works (m4a, mp3, wav, ogg, opus). When the file arrives:

```bash
bash own_voice.sh <recording> [target_seconds]       # tidies pauses and loudness, then times every word against script.txt
```

It runs `vo_prep.py`, `asr.py` and `align.py` from the kit, then `vo_final.sh`. The first run downloads the Whisper model from huggingface.co (about 500 MB): if the download is refused, the workspace needs `huggingface.co` and its download host (for example `us.aws.cdn.hf.co`) allowed. Check the output: `diff` lists words heard differently (a spelling difference is fine; a skipped or misread word means the recording differs from the script: ask for that line again or change the script to match), and "words that span a pause" must be empty. Give `target_seconds` only to speed a slow reading up (at most 1.10x).

## 4. Scene and previews (free)

Exactly as section 4 of the `3d-engineering-video` skill: start from the scene template, write `keywords.txt`, preview with stills and contact sheets (look at them yourself), run `python3 scene_check.py <scene>.py` after every change, and take a still at every peak second it prints. Preview at 540x960, the size the final render uses: `python3 <scene>.py still 540 960 8 st/r1 <seconds>`. Before the long render, render 30 consecutive frames with `python3 <scene>.py anim 540 960 8 st/speed <first> <first+29> 1` and time it to correct the render estimate.

## 5. Render on the CPU

```bash
cd ~/jobs/videoNN && mkdir -p logs && nohup bash render_cpu.sh > logs/cpu.log 2>&1 &
tail -2 logs/cpu.log                                   # progress: "frames N / TOTAL"
```

Defaults: 540x960, 8 samples with denoising, one process using every core (override with `RX`, `RY`, `SPP`, `PROCS`; `PY` if bpy lives in a venv). Frames already rendered are skipped, so after an interruption run the same command again. Long commands must run in the background and be polled with short commands. If the workspace may be reclaimed while idle (a cloud session), keep the user informed and check progress at intervals. When `CPU_DONE` appears, the log shows the probe of the final video and the clean master, the loudness, and the frame-scan summary. Look at `qa/final_1.jpg` to `final_3.jpg` and the crops yourself, and classify any scan suspects as in `GUIDE.md` section 4. To fix a few seconds, delete those frames from `frames/`, fix the scene, and run `render_cpu.sh` again.

## 6. Deliver and archive

Give the user the final MP4 and the clean master as files (copy them to where the user can open them, such as an outputs or project folder). Report, conclusion first: duration, voice engine and name, render time, what was checked (frame scan, format, loudness), and what was not: Claude has not listened to the voice or watched the motion, so ask the user to watch it before publishing. Music and sound effects are not included; the clean master is there for that.

Archive as in section 6 of the `3d-engineering-video` skill: `job.env`, `script.txt`, `keywords.txt`, `words.json`, the scene script, contact sheets and a short production record with the measured render time per frame.

## Limits

- Tested in a cloud workspace with 4 CPU cores: a simple scene ran at about 3.3 seconds per frame and the swimming-pool example at about 5 seconds per frame at 540x960.
- edge-tts uses Microsoft's free Edge read-aloud service without an official API. It is fine for learning and personal videos; check Microsoft's terms before commercial use, or switch to the paid route.
- The 540x960 render is scaled up 2x, so fine text inside the scene is softer than in the paid route. Keep in-scene labels large.
