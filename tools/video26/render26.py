"""Video 26: leopard-escape hook with its own sound lowered and an impact sound, six mirrored clips from two
compilation parts cut to the woman's narration (five parts joined in order). Green screen keyed only.
Number changes use a Christmas card (snow, star, red number, bell chime) instead of "Nummer".
Woman bottom-left, captions on the right. Metadata is stripped afterwards."""
import sys, json, math, random, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont

U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
WD = sys.argv[1]
HOOK = f"{U}/cc0bc98e-lv_0_20261226123206.mp4"
IN = [f"{U}/ddf4e5f8-1000096426.mp4", HOOK, f"{U}/a4220895-1000096427.mp4"]
WOMAN = f"{WD}/woman_ds.mkv"  # green spill removed by video13/keyfix.py
ALPHA = f"{WD}/alphak.mkv"    # green key only
BOX = {}
GRADE = "eq=saturation=1.2:contrast=1.06:brightness=0.01"
OUT = sys.argv[2]
W, H, FPS = 1080, 1920, 30
TOTAL = 136.40
H0, H1 = 0.00, 5.15
FA = 59.60 + 17.20 * 17.82 / 20.40   # where the fox clip switches file

# (input, src_start, src_end, out_start, out_end, card)
SEGS = [
    (1, H0, H1, 0.00, 4.54, None),            # hook
    (0, 0.00, 0, 4.54, 5.15, "6"),
    (0, 0.00, 19.35, 5.15, 26.34, None),      # small snake swallows an egg
    (0, 20.05, 0, 26.34, 26.95, "5"),
    (0, 20.05, 41.05, 26.95, 59.00, None),    # bird will not leave the motorbike
    (0, 41.80, 0, 59.00, 59.60, "4"),
    (0, 41.80, 59.00, 59.60, FA, None),       # fox steals a golf ball
    (2, 0.00, 3.20, FA, 77.42, None),
    (2, 3.85, 0, 77.42, 78.05, "3"),
    (2, 3.85, 20.65, 78.05, 98.90, None),     # elephant massage
    (2, 21.25, 0, 98.90, 99.50, "2"),
    (2, 21.25, 38.80, 99.50, 117.26, None),   # Spider-Man chased by playful dogs
    (2, 39.45, 0, 117.26, 117.85, "1"),
    (2, 39.45, 57.90, 117.85, TOTAL, None),   # baby crocodiles hatch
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
fc.append(f"[bg][wo]overlay=x=-10:y={H - WH}:shortest=0:eof_action=pass,unsharp=5:5:0.8,trim=duration={TOTAL},format=rgb24[v]")
rd = subprocess.Popen(["ffmpeg", "-v", "error", *ins, "-i", WOMAN, "-i", ALPHA,
                       "-filter_complex", ";".join(fc), "-map", "[v]", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                      stdout=subprocess.PIPE)

# ---------- captions ----------
FIX = {"Nr": "Nummer", "Brasilien": "Brasiliens", "komediantischen": "komödiantischen", "Schulteran": "Schuld daran", "ihn": "ihn", "Er": "Er", "Samuraiwürdig": "Samurai würdig", "stiel": "stiehl", "Mäute": "Meute", "Crocodile-Baby": "Krokodilbaby", "Nilcrocodile": "Nilkrokodil", "Crocodile-Babys": "Krokodilbabys"}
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
    if w.startswith("Crocodile-"): words[k][2] = w.replace("Crocodile-B", "Krokodilb")
    if (w, c) == ("Er", "erschien"): words[k][2] = "Er"; words[k + 1][2] = "schien"
    if (w, c) == ("folgte", "ihn"): words[k + 1][2] = "ihm"
    if (w, c) == ("das", "ist"): words[k][2] = "dass"; words[k + 1][2] = "es"
    if (w, c) == ("zu", "rief,"): words[k][2] = "zurief,"; words[k + 1][2] = ""
    if (w, c) == ("der", "Art"): words[k + 1][2] = "Art"; words[k][2] = "der"
    if w == "Platz" and c.rstrip(",.").isdigit(): words[k + 1][2] = c.rstrip(",.") + "."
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
RNG = random.Random(26)
FLAKES = [(RNG.uniform(0, W), RNG.uniform(-H, H), RNG.uniform(4, 13), RNG.uniform(500, 1100), RNG.uniform(0, 6.3)) for _ in range(170)]
RED, GOLD, GREEN = (214, 32, 44), (255, 200, 60), (24, 120, 60)
def star(d, cx, cy, r, fill):
    pts = [(cx + (r if k % 2 == 0 else r * 0.42) * math.sin(k * math.pi / 5), cy - (r if k % 2 == 0 else r * 0.42) * math.cos(k * math.pi / 5)) for k in range(10)]
    d.polygon(pts, fill=fill, outline=(0, 0, 0), width=5)
def card(t):
    for a, b, n in CARDS:
        if a <= t < b: break
    else: return None
    u = t - a
    p = min(1, u / 0.15); sc = 1.3 - 0.3 * (1 - (1 - p) ** 3)   # quick punch-in of the number
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    for x, y, r, v, ph in FLAKES:                                # falling snow
        yy = (y + v * (u + a)) % (H + 40) - 20; xx = x + 30 * math.sin(ph + 2 * (u + a))
        d.ellipse((xx - r, yy - r, xx + r, yy + r), fill=(255, 255, 255, 230))
    for k in range(13):                                          # string of lights along the top
        x = 40 + k * 83; y = 150 + 28 * math.sin(k * 0.9)
        on = (k + int(u * 10)) % 3
        col = [RED, GOLD, GREEN][on]
        d.line((x, y, x + 83, 150 + 28 * math.sin((k + 1) * 0.9)), fill=(30, 30, 30), width=4)
        d.ellipse((x - 16, y - 4, x + 16, y + 34), fill=col, outline=(0, 0, 0), width=3)
    star(d, W / 2, 470, 110 * sc, GOLD)
    fn = ImageFont.truetype(FB, int(460 * sc))
    d.text((W / 2, 880), n, font=fn, fill=RED, anchor="mm", stroke_width=16, stroke_fill=(255, 255, 255))
    return im

BELLS = "".join(f"aevalsrc='0.22*(sin(2*PI*1568*t)+0.5*sin(2*PI*3136*t)+0.35*sin(2*PI*2349*t))*exp(-6*t)"
                f"+0.15*(sin(2*PI*1976*(t-0.12))+0.4*sin(2*PI*3952*(t-0.12)))*exp(-7*(t-0.12))*gt(t,0.12)'"
                f":s=48000:d=0.9,aformat=channel_layouts=stereo,adelay={int(a * 1000)}|{int(a * 1000)}[j{i}];"
                for i, (a, _, _) in enumerate(CARDS))
wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                       "-i", "-", "-i", WOMAN, "-i", HOOK, "-filter_complex",
                       f"[2:a]atrim={H0}:{H1},asetpts=PTS-STARTPTS,atempo={(H1 - H0) / SEGS[0][4]:.4f},volume=0.12,aresample=48000[h];"
                       "aevalsrc='(0.9*sin(2*PI*(42+90*exp(-9*t))*t)*exp(-2.6*t)+0.45*(random(0)*2-1)*exp(-14*t))*0.55'"
                       ":s=48000:d=1.6,lowpass=f=900,aformat=channel_layouts=stereo[b];"
                       + BELLS + "[1:a]aresample=48000[v];[v][h][b]" + "".join(f"[j{i}]" for i in range(len(CARDS))) + f"amix=inputs={3 + len(CARDS)}:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]",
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
