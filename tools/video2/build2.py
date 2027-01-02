"""Timeline for video #2: the user's voiceover is the master clock (untouched); video segments are
retimed / trimmed / slowed to sit under the matching sentences. Also builds captions, callouts, SFX, music."""
import os, sys, json
D = os.path.dirname(os.path.abspath(__file__))
import numpy as np, soundfile as sf, librosa

SR = 44100
VO_LEN = 61.13
OUTRO = 61.15
TOTAL = 63.65
N = int(TOTAL * SR)
rng = np.random.default_rng(3)

# (out_start, out_end, src_start, src_end, story, extra)
SEGS = [
    (0.00, 0.85, 2.4, 3.5, 0, {}),
    (0.85, 1.70, 26.0, 27.0, 0, {}),
    (1.70, 2.55, 58.4, 59.3, 0, {}),
    (2.55, 3.40, 59.3, 60.3, 0, {}),
    # card 3
    (4.30, 8.30, 0.6, 5.8, 3, {}),
    (8.30, 12.00, 5.8, 10.0, 3, {}),
    (12.00, 14.50, 10.0, 12.9, 3, {}),
    (14.50, 17.20, 13.3, 16.4, 3, {}),
    (17.20, 21.15, 14.0, 16.37, 3, {"replay": True, "zoom": 1.7, "cx": 0.22, "cy": 0.42}),
    # card 2
    (22.05, 24.20, 19.3, 21.6, 2, {}),
    (24.20, 30.40, 21.6, 29.0, 2, {}),
    (30.40, 32.80, 30.6, 33.4, 2, {}),
    (32.80, 36.20, 34.0, 38.0, 2, {}),
    (36.20, 39.30, 38.0, 42.0, 2, {}),
    # card 1
    (40.15, 43.60, 43.0, 47.0, 1, {}),
    (43.60, 47.10, 47.0, 51.0, 1, {}),
    (47.10, 49.45, 51.0, 53.8, 1, {}),
    (49.45, 52.90, 55.0, 59.2, 1, {}),
    (52.90, 55.40, 59.2, 62.3, 1, {}),
    (55.40, 61.15, 58.0, 60.85, 1, {"replay": True, "zoom": 1.35, "cx": 0.5, "cy": 0.55}),
]
CARDS = [
    {"n": 3, "s": 3.40, "e": 4.30, "label": "ELEFANT RUTSCHT AUS"},
    {"n": 2, "s": 21.15, "e": 22.05, "label": "4.000 VÖGEL"},
    {"n": 1, "s": 39.30, "e": 40.15, "label": "NASHORN vs. LÖWE"},
]
segs = []
prev = None
for (a, b, s0, s1, story, ex) in SEGS:
    cut = prev is None or abs(prev - s0) > 0.05
    segs.append({"a": a, "b": b, "s0": s0, "s1": s1, "story": story, "cut": cut, **ex})
    prev = s1
    print(f"{a:6.2f}-{b:6.2f}  src {s0:5.2f}-{s1:5.2f}  speed {(s1 - s0) / (b - a):.2f}{'  REPLAY' if ex.get('replay') else ''}")

# ---------------- captions from the voiceover (words fixed where Whisper misheard) ----------------
vo = json.load(open(f"{D}/vo16.json"))
FIX = {"Gnü": "Gnu", "Nasehorn": "Nashorn", "runden": "ruhenden", "Vosegler": "Vaux-Segler"}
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
        w = w.replace("-Bundestadt", "-Bundesstaat")
        core = w.strip(",.!?")
        if core in FIX: w = w.replace(core, FIX[core])
        if w == "sein" and si == 6: w = "seinen"
        kind = "n" if core in ("Nummer", "drei", "zwei", "eins") and s["text"].strip().startswith("Nummer") and w.split(",")[0] in ("Nummer", "drei", "zwei", "eins") and a - s["start"] < 0.4 else "t"
        words.append({"w": w, "s": round(a, 3), "e": round(b, 3), "seg": si, "kind": kind})

CALL = [("stürzt", "AUSGERUTSCHT!", "ff3d5a"), ("trompetet", "TÖRÖÖÖ!", "ff8a00"), ("Gnu", "DAS GNU!", "ffc800"),
        ("peinlichen", "PEINLICH!", "ff3d5a"), ("4.000", "4.000 VÖGEL", "00d2ff"), ("Schornstein", "SCHORNSTEIN!", "ff8a00"),
        ("Nase", "NASE AN NASE", "ffc800"), ("Sehkraft", "FAST BLIND", "b04dff"), ("stürmt", "ATTACKE!", "ff3d5a"),
        ("panisch", "PANIK!", "ff8a00")]
callouts = []
for key, txt, col in CALL:
    w = next(w for w in words if w["w"].strip(",.!?") == key)
    callouts.append({"text": txt, "color": col, "s": w["s"], "e": w["s"] + 1.3})

json.dump({"segs": segs, "cards": CARDS, "words": words, "callouts": callouts, "total": TOTAL, "outro": OUTRO},
          open(f"{D}/tl2.json", "w"), ensure_ascii=False, indent=1)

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
for c in CARDS:
    put(riser(), c["s"] - 0.7, 0.5); put(whoosh(), c["s"] - 0.12, 0.8); put(boom(), c["s"] + 0.08, 0.8)
    put(ding(1046.5), c["s"] + 0.1, 0.5); put(whoosh(0.45, False), c["e"] - 0.18, 0.6)
put(boom(), 0.0, 0.6)
for sg in segs:
    if sg["story"] == 0 and sg["a"] > 0: put(whoosh(0.35), sg["a"] - 0.15, 0.6)
    if sg.get("replay"): put(rewind(), sg["a"] - 0.1, 0.8)
for co in callouts:
    put(pop(), co["s"], 0.9); put(ding(1567.98, 0.6), co["s"] + 0.03, 0.35)
put(whoosh(0.5), OUTRO - 0.15, 0.7); put(ding(1318.5), OUTRO + 0.15, 0.5); put(ding(1975.5), OUTRO + 0.4, 0.35)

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
sf.write(f"{D}/sfx2.wav", np.clip(sfx, -1, 1), SR)
sf.write(f"{D}/music2.wav", np.clip(music, -1, 1), SR)
print(len(words), "words;", [c["text"] for c in callouts])
print(" ".join(w["w"] for w in words))
