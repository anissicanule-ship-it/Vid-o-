"""Video 5: hook (whole, unmirrored) + three mirrored countdown clips cut to the woman's narration, with "Nummer" cards.
The woman is matted (RVM) and sits bottom-left; captions sit on the right. Her audio is used as-is."""
import sys, json, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont

U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
HOOK, MAIN, WOMAN = f"{U}/868552af-lv_0_20261207072858.mp4", f"{U}/9c96549b-1000094967.mp4", f"{U}/487ea42c-lv_0_20261207073114.mp4"
WD = sys.argv[1]
OUT = sys.argv[2]
W, H, FPS = 1080, 1920, 30
TOTAL = 73.20

# (src, src_start, src_end, out_start, out_end)
# src -1 = "Nummer" card: frozen, blurred first frame of the next clip
SEGS = [
    (0, 0.00, 6.10, 0.00, 3.80),     # hook, whole clip, not mirrored
    (-1, 0.00, 0, 3.80, 4.45),       # Nummer 3
    (1, 0.00, 21.65, 4.45, 25.40),   # cobra
    (-1, 22.40, 0, 25.40, 26.25),    # Nummer 2
    (1, 22.40, 45.77, 26.25, 51.00), # cow vs goat
    (-1, 46.50, 0, 51.00, 51.62),    # Nummer 1
    (1, 46.50, 59.27, 51.62, 63.45), # macaque at the table
    (1, 59.27, 69.10, 63.45, TOTAL), # macaque walks to the visitors
]
CARDS = [(3.80, 4.45, "3"), (25.40, 26.25, "2"), (51.00, 51.62, "1")]

# ---------- base video: timeline + matted woman ----------
fc = []
for i, (s, a, b, oa, ob) in enumerate(SEGS):
    if s == -1:
        fc.append(f"[1:v]trim=start={a}:duration=0.04,setpts=PTS-STARTPTS,fps={FPS},tpad=stop_mode=clone:stop_duration=2,"
                  f"scale={W}:{H}:flags=lanczos,setsar=1,hflip,boxblur=24:2,eq=brightness=-0.12:saturation=0.8,"
                  f"trim=duration={ob - oa:.4f},setpts=PTS-STARTPTS[s{i}]")
        continue
    k = (b - a) / (ob - oa)
    flip = ",hflip" if s == 1 else ""
    fc.append(f"[{s}:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{k:.5f},fps={FPS},"
              f"hqdn3d=1.5:1.5:3:3,scale={W}:{H}:flags=lanczos,setsar=1{flip},"
              f"trim=duration={ob - oa:.4f},setpts=PTS-STARTPTS[s{i}]")
fc.append("".join(f"[s{i}]" for i in range(len(SEGS))) + f"concat=n={len(SEGS)}:v=1:a=0[bg]")
WH = 830; WW = round(480 * WH / 852)
fc.append(f"[2:v][3:v]alphamerge,scale={WW}:{WH}:flags=lanczos[wo]")
fc.append(f"[bg][wo]overlay=x=-10:y={H - WH}:shortest=0:eof_action=pass,unsharp=5:5:0.5,trim=duration={TOTAL},format=rgb24[v]")
rd = subprocess.Popen(["ffmpeg", "-v", "error", "-i", HOOK, "-i", MAIN, "-i", WOMAN, "-i", f"{WD}/alpha2.mkv",
                       "-filter_complex", ";".join(fc), "-map", "[v]", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                      stdout=subprocess.PIPE)

# ---------- captions ----------
FIX = {"Cobra": "Kobra", "initiieren": "injizieren", "markaken": "Makaken", "schupsen": "schubsen",
       "Gegnerinnen": "Gegnerin", "gingen": "ging", "empfing": "empfingen"}
words = []
for s in json.load(open(f"{WD}/w.json")):
    for a, b, w in s["words"]:
        w = w.strip()
        core = w.strip(",.!?")
        if core in FIX: w = w.replace(core, FIX[core])
        words.append([a, b, w])
J = {("fest", "hielt"): "festhielt", ("wieder", "erkennen"): "wiedererkennen", ("bis", "sein"): "Biss sein"}
i, out = 0, []
while i < len(words):
    if i + 1 < len(words) and (words[i][2], words[i + 1][2].strip(",.")) in J:
        tail = words[i + 1][2][len(words[i + 1][2].rstrip(",.")):]
        out.append([words[i][0], words[i + 1][1], J[(words[i][2], words[i + 1][2].strip(",."))] + tail]); i += 2; continue
    out.append(words[i]); i += 1
words = []
for a, b, w in out:  # "Kuhstand" -> "Kuh stand", "Kobra sind" -> "Kobras sind"
    if w == "Kuhstand": m = (a + b) / 2; words += [[a, m, "Kuh"], [m, b, "stand"]]; continue
    words.append([a, b, w])
for k in range(len(words) - 1):
    if words[k][2] == "Kobra" and words[k + 1][2] == "sind": words[k][2] = "Kobras"
    if words[k][2] == "dass" and words[k + 1][2] == "um": words[k][2] = "das"
    if words[k][2] == "den" and words[k + 1][2] == "sie" and words[k - 1][2].startswith("wiedererkennen"): words[k][2] = "denen"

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
WHITE, HI = (255, 255, 255), (255, 206, 46)  # warm yellow: new colour for this video
RIGHT, CY = W - 40, 1430
_cache = {}
def caption(t):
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
