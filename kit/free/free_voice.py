"""free_voice.py - free voice-over + word timings, no Higgsfield, no credits. Replaces generate_audio + vo_prep.py + asr.py + align.py.

  python3 free_voice.py [--engine auto|edge|gtts|espeak] [--voice id-ID-ArdiNeural] [--rate +8%] [--lang id] [--pause 0.28] [script.txt]

Writes, in the current folder: vo_proc.wav (48 kHz mono, about -14 LUFS) and words.json ({"dur", "words": [[sentence_id, word, start, end]...]})
in exactly the format the kit's captions.py, kitjob.py and scene scripts read. Then run vo_final.sh as usual.

Each script line (S01|text) is spoken separately, trimmed to its speech, and joined with --pause seconds of silence, so every line
start is exact. Word times inside a line:
  edge    Microsoft Edge read-aloud voices (pip install edge-tts; needs internet to speech.platform.bing.com). Gives real word timings.
          Indonesian: id-ID-ArdiNeural (male), id-ID-GadisNeural (female). English: en-US-AndrewNeural, en-US-AvaNeural.
  gtts    Google Translate voice (pip install gTTS; needs internet to translate.google.com). No word timings: shared out by syllables.
  espeak  espeak-ng, fully offline but robotic (apt install espeak-ng). No word timings: shared out by syllables.
  auto    tries edge, then gtts, then espeak, and prints which one worked.
Syllable-shared timings are good enough for captions; do not hang an exact visual cue on a word in the middle of a long line.
"""
import argparse, asyncio, difflib, json, os, re, shutil, subprocess, sys, tempfile
import numpy as np

SR = 48000; HOP = SR // 100
ap = argparse.ArgumentParser()
ap.add_argument('script', nargs='?', default='script.txt')
ap.add_argument('--engine', default='auto'); ap.add_argument('--lang', default=os.environ.get('LANG_CODE', 'id'))
ap.add_argument('--voice', default=None); ap.add_argument('--rate', default='+8%'); ap.add_argument('--pause', type=float, default=0.28)
A = ap.parse_args()
VOICE = A.voice or {'id': 'id-ID-ArdiNeural', 'en': 'en-US-AndrewNeural'}.get(A.lang, 'id-ID-ArdiNeural')
norm = lambda s: re.sub(r'[^a-z]', '', s.lower())
rows = [l.rstrip('\n').split('|', 1) for l in open(A.script, encoding='utf8') if l.strip()]
if any(re.search(r'\d', t) for _, t in rows): sys.exit('script.txt: write numbers as words first')
TMP = tempfile.mkdtemp(prefix='fv_')

def load(f):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    if not raw: raise RuntimeError(f'no audio in {f}')
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)
def save(x, f):
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-c:a', 'pcm_s16le', f], stdin=subprocess.PIPE)
    p.communicate(x.astype(np.float32).tobytes())
def speech_span(x):
    n = len(x) // HOP; e = 20 * np.log10(np.sqrt((x[:n * HOP].reshape(n, HOP) ** 2).mean(axis=1)) + 1e-9)
    act = np.where(e > np.percentile(e, 95) - 38)[0]
    return (act[0] / 100, (act[-1] + 1) / 100) if len(act) else (0.0, len(x) / SR)
def syl(w): return max(len(re.findall(r'[aeiouy]+' if A.lang == 'en' else r'[aiueo]', norm(w))), 1)

# ---------------------------------------------------------------- engines: text -> (audio file, [(word, start_s, end_s)] or None)
def tts_edge(text, out):
    import edge_tts, ssl
    import edge_tts.communicate as ec
    ca = os.environ.get('SSL_CERT_FILE') or os.environ.get('REQUESTS_CA_BUNDLE')   # workspaces behind a TLS proxy use their own CA bundle
    if ca and os.path.exists(ca): ec._SSL_CTX = ssl.create_default_context(cafile=ca)
    proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy') or None  # aiohttp ignores the proxy variables unless told
    async def run():
        c = edge_tts.Communicate(text, VOICE, rate=A.rate, boundary='WordBoundary', proxy=proxy); b = []
        with open(out, 'wb') as f:
            async for ch in c.stream():
                if ch['type'] == 'audio': f.write(ch['data'])
                elif ch['type'] == 'WordBoundary': b.append((ch['text'], ch['offset'] / 1e7, (ch['offset'] + ch['duration']) / 1e7))
        return b
    for attempt in range(8):                       # the free service sometimes answers with no audio: wait and try again
        try: return out, asyncio.run(run())
        except Exception as ex:
            if attempt == 7 or 'NoAudioReceived' not in type(ex).__name__: raise
            import time; time.sleep(3 * (attempt + 1)); print('  edge: no audio, retrying')
def tts_gtts(text, out):
    from gtts import gTTS
    gTTS(text, lang=A.lang).save(out); return out, None
def tts_espeak(text, out):
    exe = shutil.which('espeak-ng') or shutil.which('espeak')
    if not exe: raise RuntimeError('espeak-ng is not installed')
    out = out[:-4] + '.wav'; subprocess.run([exe, '-v', A.lang, '-s', '165', '-w', out, text], check=True); return out, None
ENGINES = {'edge': tts_edge, 'gtts': tts_gtts, 'espeak': tts_espeak}
order = ['edge', 'gtts', 'espeak'] if A.engine == 'auto' else [A.engine]
engine = None
for name in order:                                   # probe with the first line; the first engine that works is used for every line
    try:
        ENGINES[name](rows[0][1].replace(' / ', ' '), os.path.join(TMP, 'probe.mp3')); engine = name; break
    except Exception as ex: print(f'engine {name} failed: {type(ex).__name__}: {str(ex)[:160]}')
if not engine: sys.exit('no voice engine worked. Allow internet access to speech.platform.bing.com (edge) or translate.google.com (gtts), or install espeak-ng')
print('engine', engine, '| voice', VOICE if engine == 'edge' else A.lang)

# ---------------------------------------------------------------- speak each line, trim it, time its words
pieces, words, t = [np.zeros(int(SR * 0.02))], [], 0.02
for k, (sid, text) in enumerate(rows):
    spoken = text.replace(' / ', ' ')
    f, bnd = ENGINES[engine](spoken, os.path.join(TMP, f'{sid}.mp3'))
    x = load(f); a, b = speech_span(x); a = max(a - 0.02, 0); b = min(b + 0.04, len(x) / SR)
    seg = x[int(a * SR):int(b * SR)]; L = len(seg) / SR
    sw = [w for w in text.split() if norm(w)]                     # the caption tokens of this line, same rule as captions.py
    st = [None] * len(sw); en = [None] * len(sw)
    if bnd:                                                       # real timings: match the engine's words to the script's words
        bw = [norm(w) for w, _, _ in bnd]; sm = difflib.SequenceMatcher(None, bw, [norm(w) for w in sw], autojunk=False)
        for i, j, n in sm.get_matching_blocks():
            for q in range(n): st[j + q], en[j + q] = bnd[i + q][1] - a, bnd[i + q][2] - a
    s0, s1 = 0.02, L - 0.04                                       # fill gaps (or the whole line) by syllable count
    i = 0
    while i < len(sw):
        if st[i] is None:
            j = i
            while j < len(sw) and st[j] is None: j += 1
            g0 = en[i - 1] if i > 0 else s0; g1 = st[j] if j < len(sw) else s1
            w = [syl(sw[q]) for q in range(i, j)]; tot = sum(w); acc = 0
            for q in range(i, j): st[q] = g0 + (g1 - g0) * acc / tot; acc += w[q - i]; en[q] = g0 + (g1 - g0) * acc / tot
            i = j
        else: i += 1
    for q in range(len(sw)):
        s = max(st[q], 0.0); e = min(max(en[q], s + 0.06), L)
        if words and s + t < words[-1][2] + 0.05: s = words[-1][2] + 0.05 - t
        words.append([sid, re.sub(r'[^A-Za-z-]', '', sw[q]), round(t + s, 2), round(t + max(e, s + 0.04), 2)])
    pieces.append(seg); t += L
    if k < len(rows) - 1: pieces.append(np.zeros(int(SR * A.pause))); t += A.pause
    print(f'{sid} {L:5.2f} s  {len(sw)} words  {"timed" if bnd else "syllables"}')
for q in range(len(words) - 1): words[q][3] = min(words[q][3], words[q + 1][2])
pieces.append(np.zeros(int(SR * 0.10))); y = np.concatenate(pieces)
save(y, os.path.join(TMP, 'raw.wav'))
lufs = lambda f: float(re.findall(r'I:\s+(-?[\d.]+) LUFS', subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr)[-1])
gain = -13.0 - lufs(os.path.join(TMP, 'raw.wav'))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', os.path.join(TMP, 'raw.wav'), '-af', f'volume={gain:.2f}dB,alimiter=limit=0.84:attack=5:release=50:level=false',
                '-ar', str(SR), '-c:a', 'pcm_s16le', 'vo_proc.wav'], check=True)
dur = round(len(load('vo_proc.wav')) / SR, 3)
json.dump({'dur': dur, 'words': words, 'engine': engine, 'voice': VOICE if engine == 'edge' else A.lang}, open('words.json', 'w'), ensure_ascii=False)
shutil.rmtree(TMP, ignore_errors=True)
print(f'wrote vo_proc.wav ({dur} s, {lufs("vo_proc.wav")} LUFS) and words.json ({len(words)} words, engine {engine})')
