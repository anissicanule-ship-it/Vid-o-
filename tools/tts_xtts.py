"""German voiceover cloned from the user's reference voice with XTTS-v2.
The user personally accepted the Coqui CPML (non-commercial) licence for this project."""
import os, sys, json, subprocess
os.environ["COQUI_TOS_AGREED"] = "1"
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import torch, numpy as np, soundfile as sf, librosa
from TTS.api import TTS
from script_de import SEGMENTS

torch.set_num_threads(4)
os.makedirs(f"{D}/tts_xtts", exist_ok=True)
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cpu")
model = tts.synthesizer.tts_model
# speaker conditioning from the whole reference (long window keeps her intonation / speaking style)
gpt_lat, spk_emb = model.get_conditioning_latents(audio_path=[f"{D}/ref_clean.wav"], gpt_cond_len=30,
                                                   gpt_cond_chunk_len=6, max_ref_length=30)

def synth(text, speed, seed):
    torch.manual_seed(seed)
    out = model.inference(text, "de", gpt_lat, spk_emb, temperature=0.7, top_p=0.85, top_k=50,
                          repetition_penalty=5.0, length_penalty=1.0, speed=speed, enable_text_splitting=False)
    y = np.asarray(out["wav"], np.float32)
    y, _ = librosa.effects.trim(y, top_db=38)
    return y

only = set(int(x) for x in sys.argv[1:]) if len(sys.argv) > 1 else None
lens = {}
for i, (st, en, text, kind) in enumerate(SEGMENTS):
    if only is not None and i not in only:
        continue
    slot = en - st + (0.25 if kind == "t" else 0.15)
    # a few takes at natural speed, keep the one that fits best
    best = None
    for seed, speed in [(1, 1.0), (2, 1.0), (3, 1.1), (4, 1.2)]:
        y = synth(text, speed, seed)
        d = len(y) / 24000
        if best is None or abs(min(0, slot - d)) < abs(min(0, slot - best[1])):
            best = (y, d, speed)
        if d <= slot:
            break
    y, d, speed = best
    raw = f"{D}/tts_xtts/raw{i:02d}.wav"
    sf.write(raw, y, 24000)
    tempo = d / slot if d > slot else 1.0
    tempo = min(tempo, 1.3)
    af = (f"atempo={tempo:.3f}," if tempo > 1.0 else "") + \
         "highpass=f=70,acompressor=threshold=-18dB:ratio=3:attack=5:release=60,aresample=44100"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", af, f"{D}/tts_xtts/seg{i:02d}.wav"], check=True)
    lens[i] = d / tempo
    print(i, f"{d:.2f}s slot {slot:.2f}s speed={speed} tempo={tempo:.2f}", text, flush=True)
json.dump(lens, open(f"{D}/tts_xtts/lens.json", "w"))
print("done")
