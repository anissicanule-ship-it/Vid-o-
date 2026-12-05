"""Retakes for given segments: several XTTS takes, keep the one whose transcript best matches the text and fits."""
import os, sys, re, subprocess, difflib
os.environ["COQUI_TOS_AGREED"] = "1"  # licence accepted by the user for this project
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import torch, numpy as np, soundfile as sf, librosa
from TTS.api import TTS
from faster_whisper import WhisperModel
from script_de import SEGMENTS

torch.set_num_threads(4)
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cpu")
model = tts.synthesizer.tts_model
gl, se = model.get_conditioning_latents(audio_path=[f"{D}/ref_clean.wav"], gpt_cond_len=30, gpt_cond_chunk_len=6, max_ref_length=30)
wm = WhisperModel("small", device="cpu", compute_type="int8")
norm = lambda s: re.sub(r"[^a-zäöüß ]", "", s.lower()).split()

for i in [int(x) for x in sys.argv[1:]]:
    st, en, text, kind = SEGMENTS[i]
    slot = en - st + 0.25
    best = None
    for seed in range(10, 18):
        speed = 1.0 if seed % 2 == 0 else 1.12
        torch.manual_seed(seed)
        y = np.asarray(model.inference(text, "de", gl, se, temperature=0.65, top_p=0.85, top_k=50,
                                       repetition_penalty=5.0, speed=speed, enable_text_splitting=False)["wav"], np.float32)
        y, _ = librosa.effects.trim(y, top_db=38)
        d = len(y) / 24000
        hyp = "".join(s.text for s in wm.transcribe(librosa.resample(y, orig_sr=24000, target_sr=16000), language="de")[0])
        sim = difflib.SequenceMatcher(None, norm(text), norm(hyp)).ratio()
        score = sim - 0.15 * max(0, d / slot - 1)
        print(i, seed, f"{d:.2f}/{slot:.2f} sim={sim:.2f}", hyp, flush=True)
        if best is None or score > best[0]:
            best = (score, y, d)
    _, y, d = best
    sf.write(f"{D}/tts_xtts/raw{i:02d}.wav", y, 24000)
    tempo = min(1.25, d / slot) if d > slot else 1.0
    af = (f"atempo={tempo:.3f}," if tempo > 1 else "") + "highpass=f=70,acompressor=threshold=-18dB:ratio=3:attack=5:release=60,aresample=44100"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{D}/tts_xtts/raw{i:02d}.wav", "-af", af, f"{D}/tts_xtts/seg{i:02d}.wav"], check=True)
    print("KEPT", i, f"{d:.2f}s tempo={tempo:.2f} score={best[0]:.2f}", flush=True)
