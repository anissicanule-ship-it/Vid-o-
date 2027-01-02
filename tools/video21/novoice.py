"""Remove the voice-over from a clip's audio with HTDemucs-6s (weights: adefossez/HTDemucs-6s safetensors).
args: weights_dir src start dur out.wav  -> everything but the vocals stem."""
import sys, json, fractions, subprocess, numpy as np, torch
from safetensors.torch import load_file
from demucs.htdemucs import HTDemucs
from demucs.apply import apply_model
wd, src, ss, dur, out = sys.argv[1:6]
cfg = json.load(open(f"{wd}/cfg.json"))
kw = json.loads(cfg["kwargs"])
for k, v in kw.items():
    if isinstance(v, dict) and v.get("_type") == "fraction": kw[k] = fractions.Fraction(v["numerator"], v["denominator"])
m = HTDemucs(**kw); m.load_state_dict(load_file(f"{wd}/m.safetensors")); m.eval()
raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", ss, "-t", dur, "-i", src, "-ac", "2", "-ar", "44100", "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
x = torch.from_numpy(np.frombuffer(raw, np.float32).reshape(-1, 2).T.copy())
with torch.no_grad(): st = apply_model(m, x[None], shifts=1, overlap=0.5)[0]
keep = sum(st[i] for i, s in enumerate(kw["sources"]) if s != "vocals")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "44100", "-ac", "2", "-i", "-", out],
               input=keep.T.contiguous().numpy().astype(np.float32).tobytes(), check=True)
