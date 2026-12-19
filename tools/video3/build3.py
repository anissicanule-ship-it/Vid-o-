"""Timeline for video #3 (light edit): the user's voiceover is the master clock (untouched); video segments are
retimed / trimmed / slowed to sit under the matching sentences. Also builds captions, callouts, SFX, music."""
import os, sys, json
D = os.path.dirname(os.path.abspath(__file__))
import numpy as np, soundfile as sf, librosa

SR = 44100
VO_LEN = 62.82
OUTRO = 62.85
TOTAL = 65.35
N = int(TOTAL * SR)
rng = np.random.default_rng(3)

# (out_start, out_end, src_start, src_end, story, extra)
SEGS = [
    (0.00, 0.94, 12.5, 13.5, 0, {}),
    (0.94, 1.88, 29.0, 30.0, 0, {}),
    (1.88, 2.82, 36.0, 37.0, 0, {}),
    (2.82, 3.75, 62.0, 63.0, 0, {}),
    # card 4
    (4.60, 8.80, 0.3, 5.2, 4, {}),
    (8.80, 13.30, 5.2, 10.4, 4, {}),
    (13.30, 20.60, 10.4, 16.8, 4, {}),
    # card 3
    (21.45, 27.32, 18.0, 25.3, 3, {}),
    (27.32, 33.84, 25.3, 31.9, 3, {}),
    (33.84, 36.05, 31.9, 34.2, 3, {}),
    # card 2
    (36.90, 40.45, 35.0, 39.4, 2, {}),
    (40.45, 45.20, 39.4, 44.3, 2, {}),
    (45.20, 48.85, 44.3, 48.05, 2, {}),
    # card 1
    (49.70, 53.80, 49.8, 54.5, 1, {}),
    (53.80, 57.55, 54.5, 58.9, 1, {}),
    (57.55, 62.85, 58.9, 64.5, 1, {}),
]
CARDS = [
    {"n": 4, "s": 3.75, "e": 4.60, "label": "TAUCHER & ALLIGATOR"},
    {"n": 3, "s": 20.60, "e": 21.45, "label": "BELUGA MACHT MIT"},
    {"n": 2, "s": 36.05, "e": 36.90, "label": "FISCH-ATTACKE"},
    {"n": 1, "s": 48.85, "e": 49.70, "label": "LÖWENBABY"},
]
segs = []
prev = None
for (a, b, s0, s1, story, ex) in SEGS:
    cut = prev is None or abs(prev - s0) > 0.05
    segs.append({"a": a, "b": b, "s0": s0, "s1": s1, "story": story, "cut": cut, **ex})
    prev = s1
    print(f"{a:6.2f}-{b:6.2f}  src {s0:5.2f}-{s1:5.2f}  speed {(s1 - s0) / (b - a):.2f}")

# ---------------- captions from the voiceover (words fixed where Whisper misheard) ----------------
vo = json.load(open(f"{D}/vo16.json"))
FIX = {"Wildtierbiolo": "Wildtierbiologe", "Aquarums": "Aquariums", "Meeresäugetier": "Meeressäugetier", "Handel": "handle", "Löwenjungen": "Löwenjunges"}
SEGFIX = {(2, "Alligator"): "Alligators", (10, "hier"): "ihr", (11, "dass"): "das", (17, "ist"): "es"}
words = []
for si, s in enumerate(vo):
    ws = [[a, b, w.strip()] for a, b, w in s["words"]]
    out = []
    for a, b, w in ws:
        if w.startswith("-") and out:           # "US" + "-Bundestadt"
            out[-1][1] = b; out[-1][2] += w; continue
        if w.startswith(".") and out and out[-1][2].isdigit():  # "4" + ".000"
            out[-1][1] = b; out[-1][2] += w; continue
        out.append([a, b, w])
    for a, b, w in out:
        w = w.replace("Yosu-", "Yeosu-").replace("-Wall", "-Wal")
        core = w.strip(",.!?")
        if core in FIX: w = w.replace(core, FIX[core])
        if (si, core) in SEGFIX: w = w.replace(core, SEGFIX[(si, core)])
        kind = "n" if core in ("Nummer", "4", "3", "2", "1") and s["text"].strip().startswith("Nummer") and w.split(",")[0] in ("Nummer", "4", "3", "2", "1") and a - s["start"] < 0.4 else "t"
        words.append({"w": w, "s": round(a, 3), "e": round(b, 3), "seg": si, "kind": kind})

for w in words:
    if w["w"] == "beobachtet,": w["w"] = "beobachtet"
words[0]["w"] = words[0]["w"].capitalize()
callouts = []
json.dump({"segs": segs, "cards": CARDS, "words": words, "callouts": callouts, "total": TOTAL, "outro": OUTRO},
          open(f"{D}/tl3.json", "w"), ensure_ascii=False, indent=1)

# ---------------- SFX ----------------
def whoosh(d=0.5, up=True):
    n = int(d * SR); x = rng.standard_normal(n)
    S = librosa.stft(x, n_fft=2048, hop_length=512); fr = librosa.fft_frequencies(sr=SR, n_fft=2048); T = S.shape[1]
    for j in range(T):
        p = j / max(1, T - 1); fc = 300 * (20 ** (p if up else 1 - p))
        S[:, j] *= np.exp(-0.5 * (np.log(fr + 1) - np.log(fc)) ** 2 / 0.35)
    y = librosa.istft(S, hop_length=512, length=n) * np.sin(np.pi * np.arange(n) / n) ** 1.5
    return y / np.abs(y).max() * 0.6
def boom(d=1.0):
    n = int(d * SR); t = np.arange(n) / SR; f = 38 + 70 * np.exp(-t / 0.06)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.35) + 0.3 * rng.standard_normal(n) * np.exp(-t / 0.03)
    y = np.tanh(2 * y); return y / np.abs(y).max() * 0.7
def ding(f0=1318.5, d=0.9):
    n = int(d * SR); t = np.arange(n) / SR
    y = sum(a * np.sin(2 * np.pi * f0 * m * t) * np.exp(-t / (0.5 / m)) for m, a in [(1, 1), (2.01, .4), (3.02, .2)])
    return y / np.abs(y).max() * 0.3
def pop(d=0.12):
    n = int(d * SR); t = np.arange(n) / SR; f = 900 * np.exp(-t / 0.03) + 250
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.03) * 0.4
def riser(d=0.7):
    n = int(d * SR); t = np.arange(n) / SR; f = 200 * (8 ** (t / d))
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + 0.25 * whoosh(d)) * (t / d) ** 2 * 0.6
def rewind(d=0.6):
    n = int(d * SR); t = np.arange(n) / SR; f = 1800 * (0.15 ** (t / d))
    y = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.15 + 0.3 * whoosh(d, False)
    return y * np.sin(np.pi * t / d)

sfx = np.zeros(N)
def put(y, at, g=1.0):
    a = int(at * SR)
    if a < 0: y = y[-a:]; a = 0
    b = min(N, a + len(y)); sfx[a:b] += g * y[: b - a]
# light: only a soft whoosh + ding on each number card, one at the start and the outro
for c in CARDS:
    put(whoosh(0.5), c["s"] - 0.15, 0.5); put(ding(1046.5), c["s"] + 0.1, 0.35)
put(whoosh(0.5), 0.0, 0.35)
put(whoosh(0.5), OUTRO - 0.15, 0.45); put(ding(1318.5), OUTRO + 0.15, 0.35)

# ---------------- light music bed ----------------
bpm = 100; beat = 60 / bpm; bar = 4 * beat
music = np.zeros(N); t = np.arange(N) / SR
chords = [[55, 65.41, 82.41], [43.65, 65.41, 87.31], [49, 61.74, 73.42], [41.2, 61.74, 82.41]]
kick = boom(0.4) * 0.35
for k in range(int(TOTAL / bar) + 1):
    a = int(k * bar * SR); b = min(N, int((k + 1) * bar * SR)); tt = t[a:b] - k * bar
    pad = sum(np.sin(2 * np.pi * f * 2 * tt) + 0.3 * np.sin(2 * np.pi * f * 4 * tt + 0.5) for f in chords[k % 4])
    music[a:b] += 0.05 * pad * np.minimum(1, tt / 0.4) * np.minimum(1, (bar - tt) / 0.4)
    for q in range(4):
        kk = int((k * bar + q * beat) * SR)
        if kk + len(kick) < N: music[kk:kk + len(kick)] += kick
        hh = int((k * bar + q * beat + beat / 2) * SR); L = int(0.04 * SR)
        h = np.diff(rng.standard_normal(L) * np.exp(-np.arange(L) / SR / 0.01) * 0.05, prepend=0)
        if hh + L < N: music[hh:hh + L] += h
music *= np.minimum(1, t / 1.0) * np.clip((TOTAL - t) / 1.5, 0, 1)
sf.write(f"{D}/sfx3.wav", np.clip(sfx, -1, 1), SR)
sf.write(f"{D}/music3.wav", np.clip(music, -1, 1), SR)
print(len(words), "words")
print(" ".join(w["w"] for w in words))
print([w["w"] for w in words if w["kind"] == "n"])
