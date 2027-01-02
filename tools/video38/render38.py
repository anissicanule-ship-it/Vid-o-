"""Video 38 (English): crocodile-on-the-boat hook (own sound lowered, impact sound), ten mirrored clips from two
files cut to the avatar's numbers 10 to 1. Avatar (four parts, in order) background removed, microphone kept,
bottom-left. Captions on the right. Metadata is stripped afterwards."""
import sys, json, math, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont

U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
WD = sys.argv[1]
HOOK = f"{U}/5fb77a32-VN20270101_214735.mp4"
IN = [f"{U}/e203630d-1000096914.mp4", HOOK, f"{U}/70494017-0EA1Arawh3cA.mp4"]
WOMAN = f"{WD}/woman.mkv"
ALPHA = f"{WD}/alpha.mkv"
BOX = {}
GRADE = "eq=saturation=1.2:contrast=1.06:brightness=0.01"
OUT = sys.argv[2]
W, H, FPS = 1080, 1920, 30
TOTAL = 109.20
H0, H1 = 0.00, 3.50

# (input, src_start, src_end, out_start, out_end, card)
SEGS = [
    (1, H0, H1, 0.00, 3.02, None),            # hook: crocodile on the boat
    (0, 0.00, 0, 3.02, 3.62, "10"),
    (0, 0.00, 8.30, 3.62, 13.32, None),  # deer boxing
    (0, 9.07, 0, 13.32, 13.92, "9"),
    (0, 9.07, 18.90, 13.92, 24.66, None),  # cockatoo picks the cup
    (0, 19.90, 0, 24.66, 25.26, "8"),
    (0, 19.90, 27.60, 25.26, 36.06, None),  # lioness charges the herd
    (0, 28.60, 0, 36.06, 36.66, "7"),
    (0, 28.60, 36.40, 36.66, 46.76, None),  # hens peck the chick
    (0, 37.27, 0, 46.76, 47.36, "6"),
    (0, 37.27, 40.00, 47.36, 51.41, None),  # cormorant steals the fish
    (2, 0.15, 3.30, 51.41, 56.08, None),  # cormorant (second file)
    (2, 5.40, 0, 56.08, 56.68, "5"),
    (2, 5.40, 14.70, 56.68, 67.66, None),  # leopard and the porcupine
    (2, 15.30, 0, 67.66, 68.26, "4"),
    (2, 15.30, 23.00, 68.26, 77.94, None),  # white kitten and the dog
    (2, 23.80, 0, 77.94, 78.54, "3"),
    (2, 23.80, 31.85, 78.54, 87.86, None),  # leopard with a warthog piglet
    (2, 32.50, 0, 87.86, 88.46, "2"),
    (2, 32.50, 40.00, 88.46, 98.08, None),  # toad and the insect
    (2, 40.57, 0, 98.08, 98.68, "1"),
    (2, 40.57, 50.60, 98.68, TOTAL, None),  # cheetahs and the fawn
]
CARDS = [(oa, ob, c) for (_, _, _, oa, ob, c) in SEGS if c]
def arrow(t): return None

# ---------- base video: timeline + matted woman ----------
# every segment gets its own seeked input, so ffmpeg never buffers one long source for several branches
fc, ins = [], []
for i, (s, a, b, oa, ob, c) in enumerate(SEGS):
    ins += ["-ss", f"{a:.3f}", "-t", f"{(0.2 if c else b - a + 0.2):.3f}", "-i", IN[s]]
    pre = BOX[(s, a)] + "," if (s, a) in BOX else ""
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
fc.append(f"[bg][wo]overlay=x=-10:y={H - WH}:shortest=0:eof_action=pass,"
           f"unsharp=5:5:0.8,trim=duration={TOTAL},format=rgb24[v]")
rd = subprocess.Popen(["ffmpeg", "-v", "error", *ins, "-i", WOMAN, "-i", ALPHA,
                       "-filter_complex", ";".join(fc), "-map", "[v]", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                      stdout=subprocess.PIPE)

# ---------- captions ----------
FIX = {"cheaters": "cheetahs"}
words = []
for s in json.load(open(f"{WD}/w.json")):
    for a, b, w in s["words"]:
        w = w.strip()
        core = w.strip(",.!?")
        if core in FIX: w = w.replace(core, FIX[core])
        words.append([a, b, w])
fixed = []
for w in words:
    if "nummer" in w[2].lower() and not w[2].startswith("Nummer"):
        m = (w[0] + w[1]) / 2; fixed += [[w[0], m, "verwöhnen."], [m, w[1], "Nummer"]]
    else: fixed.append(w)
words = fixed
words2 = []
for w in words:  # Whisper splits "Orang -Utans"
    if w[2].startswith("-") and words2: words2[-1][1] = w[1]; words2[-1][2] += w[2]; continue
    words2.append(w)
words = words2
for k in range(len(words) - 1):  # context-dependent mishearings
    w, c = words[k][2], words[k + 1][2]
    if (w, c) == ("Diese", "sprang"): words[k + 1][2] = "sprangen"
    if (w, c) == ("Einer", "spieltes"): words[k][2] = "Ihr"; words[k + 1][2] = "verspieltes"
    if (w, c) == ("an", "fuhr,"): words[k][2] = "anfuhr,"; words[k + 1][2] = ""
    if (w, c) == ("nahm", "die"): words[k][2] = "nahmen"
    if (w, c) == ("griff", "aber"): words[k][2] = "ergriff"
    if (w, c) == ("riesiger", "Python"): words[k][2] = "riesiger"
    if w == "schließt" and c == "sich": words[k][2] = "schließlich"; words[k + 1][2] = ""
    if w in ("Vogel,", "eine,", "wurde,", "sie,", "die.", "Katze.", "stand,") and c[0].islower() or (w, c) in (("die.", "Ohren"), ("eine,", "Gans")): words[k][2] = w.rstrip(",.")
    if w.startswith("Nummer"): words[k][2] = "Nummer"; words[k + 1][2] = {"fünf": "5", "vier": "4", "drei": "3", "zwei": "2", "eins": "1"}.get(c.rstrip(",."), c.rstrip(",.")) + "."
    if w == "Platz" and c.rstrip(",.") == "eins": words[k][2] = "Platz"; words[k + 1][2] = "1."
    if (w, c) in (("ein", "Büffel"), ("ein", "Irawadi-Delfin,"), ("ein", "Kommentar.")): words[k][2] = "einen"
    if (w, c) == ("ein", "einziges"): words[k][2] = "eine"; words[k + 1][2] = "einzige"
    if (w, c) == ("den", "Biss"): words[k][2] = "dem"
    if (w, c) == ("wohl", "behalten,"): words[k][2] = "wohlbehalten"; words[k + 1][2] = ""
    if (w, c) == ("ein", "paar,"): words[k + 1][2] = "Paar,"
    if (w, c) in (("den", "Schaf"), ("ein", "Oktopus."), ("einen", "Lagerfeuer")): words[k][2] = {"den": "ein", "ein": "einen", "einen": "ein"}[w]
    if w == "Farm-Spec-Lane": words[k][2] = "Farm"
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
    d.text((W / 2, 560), "NUMBER", font=FN, fill=WHITE, anchor="mm", stroke_width=7, stroke_fill=(0, 0, 0))
    d.text((W / 2, 860), n, font=fn, fill=HI, anchor="mm", stroke_width=14, stroke_fill=(0, 0, 0))
    return im

wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                       "-i", "-", "-i", WOMAN, "-i", HOOK, "-filter_complex",
                       f"[2:a]atrim={H0}:{H1},asetpts=PTS-STARTPTS,atempo={(H1 - H0) / SEGS[0][4]:.4f},volume=0.12,aresample=48000[h];"
                       "aevalsrc='(0.9*sin(2*PI*(42+90*exp(-9*t))*t)*exp(-2.6*t)+0.45*(random(0)*2-1)*exp(-14*t))*0.55'"
                       ":s=48000:d=1.6,lowpass=f=900,aformat=channel_layouts=stereo[b];"
                       "[1:a]aresample=48000[v];[v][h][b]amix=inputs=3:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]",
                       "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-maxrate", "14M", "-bufsize", "28M",
                       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-t", str(TOTAL), "-movflags", "+faststart", OUT],
                      stdin=subprocess.PIPE)
n, N = 0, W * H * 3
while True:
    b = rd.stdout.read(N)
    if len(b) < N: break
    fr = Image.frombuffer("RGB", (W, H), b)
    c = card(n / FPS) or caption(n / FPS) or arrow(n / FPS)
    if c is not None: fr = fr.convert("RGBA"); fr.alpha_composite(c); fr = fr.convert("RGB")
    wr.stdin.write(fr.tobytes()); n += 1
wr.stdin.close(); wr.wait(); print("frames", n)
print(" | ".join(" ".join(w[2] for w in g) for _, _, g in G))
