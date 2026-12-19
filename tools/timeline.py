"""Builds the audio timeline: German voice placement, word timings, SFX and a light music bed."""
import os, sys, json, re
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import numpy as np, soundfile as sf, librosa
from script_de import SEGMENTS

SR = 44100
TOTAL = 66.4          # 63.9 s of footage + 2.5 s outro
N = int(TOTAL * SR)
rng = np.random.default_rng(7)

# ---------------- voice placement ----------------
voice = np.zeros(N)
placed = []
prev_end = 0.0
for i, (st, en, text, kind) in enumerate(SEGMENTS):
    y, _ = librosa.load(f"{D}/tts_fit/seg{i:02d}.wav", sr=SR)
    start = max(st, prev_end + 0.06)
    a = int(start * SR)
    voice[a:a + len(y)] += y[: N - a]
    end = start + len(y) / SR
    placed.append((start, end, text, kind))
    prev_end = end
peak = np.abs(voice).max()
voice = voice / peak * 0.89

# ---------------- word timings (Whisper alignment on the TTS audio) ----------------
from faster_whisper import WhisperModel
wm = WhisperModel("small", device="cpu", compute_type="int8")
words = []
for i, (start, end, text, kind) in enumerate(placed):
    toks = text.split()
    y16, _ = librosa.load(f"{D}/tts_fit/seg{i:02d}.wav", sr=16000)
    segs, _ = wm.transcribe(y16, language="de", word_timestamps=True, initial_prompt=text)
    ww = [w for s in segs for w in s.words]
    if len(ww) == len(toks):
        times = [(start + w.start, start + w.end) for w in ww]
    else:  # proportional fallback by character count
        dur = end - start
        L = np.array([len(t) + 2 for t in toks], float)
        c = np.concatenate([[0], np.cumsum(L)]) / L.sum() * dur
        times = [(start + c[k], start + c[k + 1]) for k in range(len(toks))]
        print("fallback", i, len(ww), len(toks))
    for t, (a, b) in zip(toks, times):
        words.append({"w": t, "s": round(a, 3), "e": round(b, 3), "seg": i, "kind": kind})

# ---------------- events ----------------
CARDS = [  # countdown cards replace the original black countdown screens
    {"n": 6, "s": 2.30, "e": 3.10, "label": "WILDHUNDE vs. HIRSCH"},
    {"n": 5, "s": 13.80, "e": 14.66, "label": "HYÄNE vs. LEOPARD"},
    {"n": 4, "s": 25.73, "e": 26.57, "label": "KATZE vs. SCHLANGE"},
    {"n": 3, "s": 38.63, "e": 39.40, "label": "LÖWE vs. BÜFFEL"},
    {"n": 2, "s": 51.73, "e": 52.42, "label": "BULLE vs. LEOPARDEN"},
]
# callouts on numbers / key words said in the narration
CALL = {"Rudel": ("WILDHUNDE!", "ff4d4d"), "immer": ("ANGRIFF!", "ff8a00"),
        "Leoparden": None, "riesige": ("RIESIG!", "ff4d4d"), "Wunden.": ("WUNDEN", "ff4d4d"),
        "Büffelherde": ("ÜBERMACHT!", "ffb800"), "Fußball": ("FUSSBALL?!", "ffffff"),
        "zwei": ("2 LEOPARDEN", "ffb800"), "beide": ("FLUCHT!", "28e070")}
callouts = []
used = set()
for w in words:
    k = w["w"].strip(",.!")
    key = k if k in CALL else (w["w"] if w["w"] in CALL else None)
    if key and CALL[key] and w["kind"] == "t" and key not in used:
        used.add(key)
        callouts.append({"text": CALL[key][0], "color": CALL[key][1], "s": w["s"], "e": w["s"] + 1.4})

json.dump({"words": words, "placed": placed, "cards": CARDS, "callouts": callouts, "total": TOTAL},
          open(f"{D}/timeline.json", "w"), ensure_ascii=False, indent=1)

# ---------------- SFX synthesis ----------------
def env(n, a=0.005, r=0.3):
    t = np.arange(n) / SR
    e = np.minimum(1, t / a) * np.exp(-t / r)
    return e

def whoosh(d=0.55, up=True):
    n = int(d * SR)
    x = rng.standard_normal(n)
    X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / SR)
    out = np.zeros(n); hop = 512
    # sweep a band-pass by STFT
    S = librosa.stft(x, n_fft=2048, hop_length=hop)
    fr = librosa.fft_frequencies(sr=SR, n_fft=2048)
    T = S.shape[1]
    for j in range(T):
        p = j / max(1, T - 1)
        fc = 300 * (20 ** (p if up else 1 - p))
        S[:, j] *= np.exp(-0.5 * (np.log(fr + 1) - np.log(fc)) ** 2 / 0.35)
    y = librosa.istft(S, hop_length=hop, length=n)
    t = np.arange(n) / n
    y *= np.sin(np.pi * t) ** 1.5
    return y / np.abs(y).max() * 0.6

def boom(d=1.2):
    n = int(d * SR); t = np.arange(n) / SR
    f = 38 + 70 * np.exp(-t / 0.06)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / 0.35)
    y += 0.35 * rng.standard_normal(n) * np.exp(-t / 0.03)
    y = np.tanh(2.2 * y)
    return y / np.abs(y).max() * 0.8

def ding(f0=1318.5, d=1.0):
    n = int(d * SR); t = np.arange(n) / SR
    y = sum(a * np.sin(2 * np.pi * f0 * m * t) * np.exp(-t / (0.5 / m)) for m, a in [(1, 1), (2.01, .4), (3.02, .2), (4.1, .1)])
    y *= np.minimum(1, t / 0.002)
    return y / np.abs(y).max() * 0.35

def pop(d=0.12):
    n = int(d * SR); t = np.arange(n) / SR
    f = 900 * np.exp(-t / 0.03) + 250
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.03)
    return y * 0.45

def riser(d=0.9):
    n = int(d * SR); t = np.arange(n) / SR
    f = 200 * (8 ** (t / d))
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + 0.25 * whoosh(d, True)
    y *= (t / d) ** 2
    return y * 0.6

def tick(d=0.05):
    n = int(d * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * 2400 * t) * np.exp(-t / 0.008) * 0.3

sfx = np.zeros(N)
def put(y, at, g=1.0):
    a = int(at * SR)
    if a < 0:
        y = y[-a:]; a = 0
    b = min(N, a + len(y))
    sfx[a:b] += g * y[: b - a]

for c in CARDS:
    put(riser(0.7), c["s"] - 0.7, 0.55)
    put(whoosh(0.5), c["s"] - 0.12, 0.9)
    put(boom(), c["s"] + 0.08, 0.9)
    put(ding(1046.5), c["s"] + 0.1, 0.5)
    put(whoosh(0.45, False), c["e"] - 0.18, 0.7)
# intro title hits
put(boom(), 0.0, 0.7); put(whoosh(0.5), 0.0, 0.6)
for k in range(3):
    put(pop(), 0.35 + k * 0.42, 0.8)
for co in callouts:
    put(pop(), co["s"], 0.9); put(ding(1567.98, 0.7), co["s"] + 0.03, 0.4)
# outro
put(whoosh(0.5), 63.75, 0.8); put(ding(1318.5), 64.05, 0.6); put(ding(1975.5), 64.3, 0.4)

# ---------------- light music bed (synth pulse) ----------------
bpm = 100; beat = 60 / bpm
music = np.zeros(N)
t = np.arange(N) / SR
chords = [[55, 65.41, 82.41], [43.65, 65.41, 87.31], [49, 61.74, 73.42], [41.2, 61.74, 82.41]]
bar = 4 * beat
for k in range(int(TOTAL / bar) + 1):
    a = int(k * bar * SR); b = min(N, int((k + 1) * bar * SR))
    tt = t[a:b] - k * bar
    ch = chords[k % 4]
    pad = sum(np.sin(2 * np.pi * f * 2 * tt) + 0.3 * np.sin(2 * np.pi * f * 4 * tt + 0.5) for f in ch)
    pad *= np.minimum(1, tt / 0.4) * np.minimum(1, (bar - tt) / 0.4)
    music[a:b] += 0.05 * pad
    for q in range(4):  # kick + hat
        kk = int((k * bar + q * beat) * SR)
        y = boom(0.4) * 0.35
        if kk + len(y) < N: music[kk:kk + len(y)] += y
        hh = int((k * bar + q * beat + beat / 2) * SR)
        h = rng.standard_normal(int(0.04 * SR)) * np.exp(-np.arange(int(0.04 * SR)) / SR / 0.01) * 0.05
        h = np.diff(h, prepend=0)
        if hh + len(h) < N: music[hh:hh + len(h)] += h
music *= np.minimum(1, t / 1.0) * np.clip((TOTAL - t) / 1.5, 0, 1)

sf.write(f"{D}/voice.wav", voice, SR)
sf.write(f"{D}/sfx.wav", np.clip(sfx, -1, 1), SR)
sf.write(f"{D}/music.wav", np.clip(music, -1, 1), SR)
print(len(words), "words;", len(callouts), "callouts:", [c["text"] for c in callouts])
print("voice ends at", round(placed[-1][1], 2))
