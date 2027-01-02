"""Timeline for video #4 (plain edit): voiceover is the master clock and is not altered;
footage is mirrored and retimed per sentence. Number cards only - no SFX, no music, no animation."""
import os, json
D = os.path.dirname(os.path.abspath(__file__))
TOTAL = 79.45
# (out_start, out_end, src_start, src_end, story)
SEGS = [
    (0.00, 0.92, 2.0, 3.0, 0), (0.92, 1.84, 20.5, 21.5, 0), (1.84, 2.76, 31.0, 32.0, 0), (2.76, 3.65, 57.3, 58.3, 0),
    # card 5
    (4.45, 8.70, 0.0, 4.9, 5), (8.70, 11.85, 4.9, 8.4, 5), (11.85, 15.10, 8.4, 12.0, 5),
    # card 4
    (15.90, 21.20, 13.0, 17.1, 4), (21.20, 23.80, 17.1, 20.3, 4), (23.80, 29.85, 20.3, 25.0, 4),
    # card 3
    (30.65, 34.60, 26.0, 29.1, 3), (34.60, 39.45, 29.1, 34.3, 3), (39.45, 42.75, 34.3, 36.8, 3), (42.75, 46.05, 36.8, 39.25, 3),
    # card 2
    (46.85, 49.00, 40.25, 42.7, 2), (49.00, 54.45, 42.7, 47.1, 2), (54.45, 57.45, 47.1, 50.5, 2), (57.45, 62.55, 50.5, 54.3, 2),
    # card 1
    (63.35, 68.60, 55.3, 60.4, 1), (68.60, 74.20, 60.4, 64.4, 1), (74.20, 77.20, 64.4, 67.8, 1), (77.20, 79.45, 57.0, 59.25, 1),
]
CARDS = [
    {"n": 5, "s": 3.65, "e": 4.45, "label": "KATTA MEDITIERT"},
    {"n": 4, "s": 15.10, "e": 15.90, "label": "GORILLA-BLICK"},
    {"n": 3, "s": 29.85, "e": 30.65, "label": "LÖWE IM BAUM"},
    {"n": 2, "s": 46.05, "e": 46.85, "label": "WAPITI vs. BISON"},
    {"n": 1, "s": 62.55, "e": 63.35, "label": "SILBERRÜCKEN"},
]
segs = [{"a": a, "b": b, "s0": s0, "s1": s1, "story": st} for a, b, s0, s1, st in SEGS]
for s in segs:
    print(f'{s["a"]:6.2f}-{s["b"]:6.2f} src {s["s0"]:5.2f}-{s["s1"]:5.2f} speed {(s["s1"] - s["s0"]) / (s["b"] - s["a"]):.2f}')

vo = json.load(open(f"{D}/vo16.json"))
FIX = {"Katalimur": "Kattalemur", "ahlen": "aalen", "Blinseln": "Blinzeln", "Vapiti": "Wapiti", "Vision": "Bison", "Weichen": "weichen"}
SEGFIX = {(1, "fünf"): "fünf,", (4, "vier"): "vier,", (12, "ein"): "einen", (12, "machen,"): "machen:", (12, "hier"): "hier,",
          (16, "Ruhe."): "Ruhe", (17, "Dschungel"): "Dschungel,", (18, "aus"): "aus,"}
words = []
for si, s in enumerate(vo):
    out = []
    for a, b, w in s["words"]:
        w = w.strip()
        if w.startswith("-") and out: out[-1][1] = b; out[-1][2] += w; continue
        out.append([a, b, w])
    for a, b, w in out:
        if (si, w) in SEGFIX: w = SEGFIX[(si, w)]
        core = w.strip(",.!?:")
        if core in FIX: w = w.replace(core, FIX[core])
        if w == "Wapiti" and si in (11, 15): w = "Wapiti-" if si == 11 else w
        kind = "n" if s["text"].strip().startswith("Nummer") and core in ("Nummer", "fünf", "vier", "drei", "zwei", "eins") and a - s["start"] < 0.5 else "t"
        words.append({"w": w, "s": round(a, 3), "e": round(b, 3), "seg": si, "kind": kind})
# "Wapiti-" + "Hirsch" -> one word
for i, w in enumerate(words):
    if w["w"] == "Wapiti-" and words[i + 1]["w"] == "Hirsch":
        w["w"] = "Wapiti-Hirsch"; w["e"] = words[i + 1]["e"]; words.pop(i + 1); break
json.dump({"segs": segs, "cards": CARDS, "words": words, "total": TOTAL}, open(f"{D}/tl4.json", "w"), ensure_ascii=False, indent=1)
print(" ".join(w["w"] for w in words))
print([w["w"] for w in words if w["kind"] == "n"])
