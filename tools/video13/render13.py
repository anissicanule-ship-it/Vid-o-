"""Video 13: one English compilation sent in 11 parts (joined, captions inpainted out by desub.py into main_clean.mp4),
its own opening shot as hook, ten mirrored clips cut to the woman's narration (five parts joined) with "Nummer" cards.
Boxed clips are cropped to fill the frame. Woman matted bottom-left, captions on the right."""
import sys, json, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont

U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
WD = sys.argv[1]
IN = [f"{WD}/main_clean.mp4"]
WOMAN = f"{WD}/woman_ds.mkv"  # despilled copy from keyfix.py
HOOK = None
PRE = {}
# clips that sit in a box over a blurred copy of themselves: crop the box to 9:16 (keyed by source start)
BOX = {4.12: "crop=796:1415:142:269", 20.40: "crop=602:1071:239:424", 34.85: "crop=796:1415:142:269"}
GRADE = "eq=saturation=1.2:contrast=1.06:brightness=0.01"
OUT = sys.argv[2]
W, H, FPS = 1080, 1920, 30
TOTAL = 151.85

# (src, src_start, src_end, out_start, out_end)
# (input, src_start, src_end, out_start, out_end, card)
SEGS = [
    (0, 0.00, 3.38, 0.00, 3.30, None),    # hook: the compilation's own opening shot
    (0, 4.12, 0, 3.30, 4.00, "10"),
    (0, 4.12, 19.55, 4.00, 17.10, None),  # monkey takes the phone
    (0, 20.40, 0, 17.10, 17.85, "9"),
    (0, 20.40, 34.10, 17.85, 33.40, None),  # two dogs and the leash
    (0, 34.85, 0, 33.40, 34.10, "8"),
    (0, 34.85, 47.18, 34.10, 44.45, None),  # cow ruins the photo
    (0, 47.90, 0, 44.45, 45.10, "7"),
    (0, 47.90, 58.75, 45.10, 55.45, None),  # dog steals the meat
    (0, 59.50, 0, 55.45, 56.20, "6"),
    (0, 59.50, 75.35, 56.20, 72.80, None),  # sleeping dog and the treat
    (0, 75.40, 0, 72.80, 73.55, "5"),
    (0, 75.40, 94.35, 73.55, 88.20, None),  # diver frees the hooked fish
    (0, 95.00, 0, 88.20, 88.95, "4"),
    (0, 95.00, 102.45, 88.95, 101.60, None),  # small dog and the lizard
    (0, 102.50, 0, 101.60, 102.40, "3"),
    (0, 102.50, 119.05, 102.40, 117.85, None),  # seal and the plastic
    (0, 119.70, 0, 117.85, 118.60, "2"),
    (0, 119.70, 138.35, 118.60, 133.90, None),  # elephant takes the hat
    (0, 138.95, 0, 133.90, 134.60, "1"),
    (0, 138.95, 159.10, 134.60, TOTAL, None),  # dog rescued from the canal
]
CARDS = [(oa, ob, c) for (_, _, _, oa, ob, c) in SEGS if c]

# ---------- base video: timeline + matted woman ----------
# every segment gets its own seeked input, so ffmpeg never buffers one long source for several branches
fc, ins = [], []
for i, (s, a, b, oa, ob, c) in enumerate(SEGS):
    ins += ["-ss", f"{a:.3f}", "-t", f"{(0.2 if c else b - a + 0.2):.3f}", "-i", IN[s]]
    pre = BOX[a] + "," if a in BOX else ""
    if c:
        fc.append(f"[{i}:v]trim=duration=0.04,setpts=PTS-STARTPTS,{pre}fps={FPS},tpad=stop_mode=clone:stop_duration=2,"
                  f"scale={W}:{H}:flags=lanczos,setsar=1,hflip,boxblur=24:2,eq=brightness=-0.12:saturation=0.8,"
                  f"trim=duration={ob - oa:.4f},setpts=PTS-STARTPTS[s{i}]")
        continue
    k = (b - a) / (ob - oa)
    flip = ",hflip"
    fc.append(f"[{i}:v]trim=0:{b - a:.4f},setpts=(PTS-STARTPTS)/{k:.5f},{"framerate=" + str(FPS) if k < 0.9 else "fps=" + str(FPS)},"
              f"{pre}hqdn3d=1.5:1.5:3:3,scale={W}:{H}:flags=lanczos,setsar=1{flip},{GRADE},"
              f"trim=duration={ob - oa:.4f},setpts=PTS-STARTPTS[s{i}]")
fc.append("".join(f"[s{i}]" for i in range(len(SEGS))) + f"concat=n={len(SEGS)}:v=1:a=0[bg]")
WH = 830; WW = round(480 * WH / 852)
fc.append(f"[{len(SEGS)}:v][{len(SEGS) + 1}:v]alphamerge,scale={WW}:{WH}:flags=lanczos[wo]")
fc.append(f"[bg][wo]overlay=x=-10:y={H - WH}:shortest=0:eof_action=pass,unsharp=5:5:0.8,trim=duration={TOTAL},format=rgb24[v]")
rd = subprocess.Popen(["ffmpeg", "-v", "error", *ins, "-i", WOMAN, "-i", f"{WD}/alpha3.mkv",
                       "-filter_complex", ";".join(fc), "-map", "[v]", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                      stdout=subprocess.PIPE)

# ---------- captions ----------
FIX = {"hasgierante": "andere rannte", "Quer": "quer", "freien": "Freien", "Ars": "aß,", "stiebe": "stibitzte",
       "Hundstück": "Hund ein Stück", "stiebezen": "stibitzten", "Tiefenwerte": "Tier", "Musik,": ""}
words = []
for s in json.load(open(f"{WD}/w.json")):
    for a, b, w in s["words"]:
        w = w.strip()
        core = w.strip(",.!?")
        if core in FIX: w = w.replace(core, FIX[core])
        words.append([a, b, w])
words2 = []
for w in words:  # Whisper splits "Orang -Utans"
    if w[2].startswith("-") and words2: words2[-1][1] = w[1]; words2[-1][2] += w[2]; continue
    words2.append(w)
words = words2
for k in range(1, len(words) - 1):  # context-dependent mishearings
    a, w, c = words[k - 1][2], words[k][2], words[k + 1][2]
    if a == "stibitzte" and w == "zu": words[k][2] = ""
    if w == "wandte" and c == "sich": words[k][2] = "wand"
    if a == "Tier" and w == "sich": words[k][2] = ""
    if w == "vorher" and c == "ab,": words[k][2] = "vor ihr"
words = [w for w in words if w[2]]

groups, cur = [], []
for w in words:
    if w[2].startswith("Nummer") and cur: groups.append(cur); cur = []
    cur.append(w)
    txt = " ".join(x[2] for x in cur)
    if len(cur) >= 3 or len(txt) >= 17 or w[2][-1] in ",.!?": groups.append(cur); cur = []
if cur: groups.append(cur)
G = []
for k, g in enumerate(groups):
    e = g[-1][1] + 0.25
    if k + 1 < len(groups): e = min(e, groups[k + 1][0][0])
    G.append((g[0][0], e, g))

FB = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
F = ImageFont.truetype(FB, 64)
WHITE, HI = (255, 255, 255), (255, 206, 46)  # warm yellow, same look as video 5
RIGHT, CY = W - 40, 1430
_cache = {}
def caption(t):
    if t < SEGS[0][4]: return None  # no captions over the hook
    for s, e, g in G:
        if s <= t < e: break
    else: return None
    act = max((j for j, w in enumerate(g) if w[0] <= t), default=0)
    key = (id(g), act)
    if key in _cache: return _cache[key]
    lines, line = [], []
    for j, w in enumerate(g):  # wrap to fit the right column
        trial = " ".join(x[2] for _, x in line + [(j, w)]).upper()
        if line and F.getlength(trial) > 560: lines.append(line); line = []
        line.append((j, w))
    lines.append(line)
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    lh = 80; y0 = CY - lh * len(lines) / 2
    num = g[0][2].startswith("Nummer")
    for li, ln in enumerate(lines):
        txt = " ".join(w[2] for _, w in ln).upper()
        x = RIGHT - F.getlength(txt)
        for j, w in ln:
            col = HI if (num or j == act) else WHITE
            d.text((x, y0 + li * lh), w[2].upper(), font=F, fill=col, stroke_width=6, stroke_fill=(0, 0, 0))
            x += F.getlength(w[2].upper() + " ")
    _cache.clear(); _cache[key] = im
    return im

FN = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", 92)
def card(t):
    for a, b, n in CARDS:
        if a <= t < b: break
    else: return None
    p = min(1, (t - a) / 0.15); sc = 1.3 - 0.3 * (1 - (1 - p) ** 3)   # quick punch-in of the number
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    fn = ImageFont.truetype(FB, int(440 * sc))
    d.text((W / 2, 560), "NUMMER", font=FN, fill=WHITE, anchor="mm", stroke_width=7, stroke_fill=(0, 0, 0))
    d.text((W / 2, 860), n, font=fn, fill=HI, anchor="mm", stroke_width=14, stroke_fill=(0, 0, 0))
    return im

wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                       "-i", "-", "-i", WOMAN, "-filter_complex", "[1:a]aresample=48000[a]", "-map", "0:v", "-map", "[a]",
                       "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-maxrate", "14M", "-bufsize", "28M",
                       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", str(TOTAL), "-movflags", "+faststart", OUT],
                      stdin=subprocess.PIPE)
n, N = 0, W * H * 3
while True:
    b = rd.stdout.read(N)
    if len(b) < N: break
    fr = Image.frombuffer("RGB", (W, H), b)
    c = card(n / FPS) or caption(n / FPS)
    if c is not None: fr = fr.convert("RGBA"); fr.alpha_composite(c); fr = fr.convert("RGB")
    wr.stdin.write(fr.tobytes()); n += 1
wr.stdin.close(); wr.wait(); print("frames", n)
print(" | ".join(" ".join(w[2] for w in g) for _, _, g in G))
