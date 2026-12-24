"""Runs on Modal (CPU, about a cent): when is each letter spoken (voice/letters.json), and what does a listener hear?   modal run tools/voice/listen.py"""
import json, sys
from pathlib import Path
import modal
app = modal.App("desktop-companion-voice")
def fetch():
    import torchaudio; torchaudio.pipelines.MMS_FA.get_model()
    from faster_whisper import WhisperModel; WhisperModel("small.en", device="cpu", compute_type="int8")
image = modal.Image.debian_slim(python_version="3.11").apt_install("ffmpeg").pip_install("torch==2.5.1", "torchaudio==2.5.1", "faster-whisper==1.1.1", "numpy<2", "requests", index_url="https://pypi.org/simple").run_function(fetch)

@app.function(image=image, cpu=4, memory=8192, timeout=600)
def listen(clips):      # [(name, 16 kHz float32 bytes, words)]
    import numpy as np, torch, torchaudio, re
    from faster_whisper import WhisperModel
    B = torchaudio.pipelines.MMS_FA; model, tok, align = B.get_model(), B.get_tokenizer(), B.get_aligner(); ear = WhisperModel("small.en", device="cpu", compute_type="int8"); out = {}
    for name, raw, words in clips:
        x = np.frombuffer(raw, np.float32).copy(); w = [re.sub("[^a-z']", "", v) for v in words.split()]
        with torch.inference_mode(): em, _ = model(torch.from_numpy(x)[None]); spans = align(em[0], tok(w))
        k = len(x) / em.shape[1] / 16000
        text = " ".join(s.text.strip() for s in ear.transcribe(np.pad(x, 8000), language="en", beam_size=5)[0])
        out[name] = dict(letters=[[[c, round(s.start * k, 3), round(s.end * k, 3), round(float(s.score), 2)] for c, s in zip(v, sp)] for v, sp in zip(w, spans)], heard=text)
    return out

@app.local_entrypoint()
def main():
    import subprocess; sys.path.insert(0, "voice"); from lines import LINES
    clips = [(n, subprocess.run(["ffmpeg", "-v", "error", "-i", f"voice/takes/{t}.mp3", "-ss", str(a), "-to", str(b), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout, w) for n, t, a, b, w in LINES]
    r = listen.remote(clips); Path("voice/letters.json").write_text(json.dumps(r))
    for n, *_, w in LINES: print(f"{n:7} {w:50} | {r[n]['heard']}   ({min(l[3] for v in r[n]['letters'] for l in v)})")
