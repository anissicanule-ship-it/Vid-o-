"""German female voiceover: Piper TTS (no voice cloning)."""
import os, sys, subprocess, json
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import numpy as np, soundfile as sf, librosa
from script_de import SEGMENTS

VOICE = sys.argv[1] if len(sys.argv) > 1 else "kerstin-medium"
MODEL = f"{D}/piper/de_DE-{VOICE}.onnx"
os.makedirs(f"{D}/tts_raw", exist_ok=True)
os.makedirs(f"{D}/tts", exist_ok=True)


def piper(text, out, ls):
    subprocess.run(["piper", "-m", MODEL, "-f", out, "--length-scale", str(ls),
                    "--sentence-silence", "0.1"], input=text.encode(), check=True,
                   stderr=subprocess.DEVNULL)
    y, sr = sf.read(out)
    yt, _ = librosa.effects.trim(y, top_db=35)
    sf.write(out, yt, sr)
    return len(yt) / sr

# 1) synthesize, adapting speaking rate to the available slot
lens = {}
for i, (st, en, text, kind) in enumerate(SEGMENTS):
    slot = en - st
    out = f"{D}/tts_raw/seg{i:02d}.wav"
    ls = 0.92
    d = piper(text, out, ls)
    if d > slot:
        ls = max(0.68, ls * slot / d * 0.98)
        d = piper(text, out, ls)
    lens[i] = d
    print(i, f"{d:.2f}/{slot:.2f} ls={ls:.2f}", flush=True)

# 2) light polish: loudness normalisation
for i in range(len(SEGMENTS)):
    subprocess.run(["ffmpeg","-v","error","-y","-i",f"{D}/tts_raw/seg{i:02d}.wav","-af",
        "highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=5:release=60,aresample=44100",
        f"{D}/tts/seg{i:02d}.wav"],check=True)
json.dump(lens, open(f"{D}/tts/lens.json","w"))
print("done")
