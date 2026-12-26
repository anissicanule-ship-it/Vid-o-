"""Video 10: moray-eel hook + five mirrored clips (separate files), slow clips blended rather than duplicated,
colour/sharpness boost, cut to the woman's narration (three parts joined) with "Nummer" cards.
Woman matted bottom-left, captions on the right."""
import sys, json, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont

U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
WD = sys.argv[1]
IN = [f"{U}/c3f1b9bf-2_5249337745322585277.mp4",  # 0 hook: diver and moray eel
      f"{U}/147fc27c-2_5388573730291103189.mp4",  # 1 rooster in fresh cement
      f"{U}/fbe356aa-2_5249337745322585283.mp4",  # 2 centipedes
      f"{U}/f97f6f7f-2_5244608092976493476.mp4",  # 3 grilled geckos
      f"{U}/2a7e88f9-2_5249337745322585306.mp4",  # 4 flying squirrels in the barn
      f"{U}/70cd7f52-2_5318787641376814430.mp4"]  # 5 wapiti and the two men
WOMAN = f"{WD}/woman.mkv"
HOOK = IN[0]
PRE = {0: "crop=600:1067:60:213"}  # cut away the "REC" and "OH MY GOD" stickers at the top
GRADE = "eq=saturation=1.2:contrast=1.06:brightness=0.01"
OUT = sys.argv[2]
W, H, FPS = 1080, 1920, 30
TOTAL = 80.45

# (src, src_start, src_end, out_start, out_end)
# (input, src_start, src_end, out_start, out_end, card)
SEGS = [
    (0, 0.50, 5.70, 0.00, 4.20, None),    # hook
    (1, 0.00, 0, 4.20, 4.85, "5"),
    (1, 0.00, 8.20, 4.85, 16.75, None),   # rooster, then the roast chicken
    (2, 0.00, 0, 16.75, 17.40, "4"),
    (2, 0.00, 10.00, 17.40, 31.45, None), # centipedes
    (3, 0.00, 0, 31.45, 32.25, "3"),
    (3, 0.00, 10.00, 32.25, 45.20, None), # geckos
    (4, 4.50, 0, 45.20, 45.95, "2"),
    (4, 4.50, 16.60, 45.95, 62.35, None), # flying squirrels
    (5, 0.00, 0, 62.35, 63.10, "1"),
    (5, 0.00, 19.35, 63.10, TOTAL, None), # wapiti
]
CARDS = [(oa, ob, c) for (_, _, _, oa, ob, c) in SEGS if c]

# ---------- base video: timeline + matted woman ----------
fc = []
for i, (s, a, b, oa, ob, c) in enumerate(SEGS):
    pre = PRE.get(s, "") + ("," if s in PRE else "")
    if c:
        fc.append(f"[{s}:v]trim=start={a}:duration=0.04,setpts=PTS-STARTPTS,{pre}fps={FPS},tpad=stop_mode=clone:stop_duration=2,"
                  f"scale={W}:{H}:flags=lanczos,setsar=1,hflip,boxblur=24:2,eq=brightness=-0.12:saturation=0.8,"
                  f"trim=duration={ob - oa:.4f},setpts=PTS-STARTPTS[s{i}]")
        continue
    k = (b - a) / (ob - oa)
    flip = ",hflip"
    fc.append(f"[{s}:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{k:.5f},{"framerate=" + str(FPS) if k < 0.9 else "fps=" + str(FPS)},"
              f"{pre}hqdn3d=1.5:1.5:3:3,scale={W}:{H}:flags=lanczos,setsar=1{flip},{GRADE},"
              f"trim=duration={ob - oa:.4f},setpts=PTS-STARTPTS[s{i}]")
fc.append("".join(f"[s{i}]" for i in range(len(SEGS))) + f"concat=n={len(SEGS)}:v=1:a=0[bg]")
WH = 830; WW = round(480 * WH / 852)
fc.append(f"[6:v][7:v]alphamerge,scale={WW}:{WH}:flags=lanczos[wo]")
fc.append(f"[bg][wo]overlay=x=-10:y={H - WH}:shortest=0:eof_action=pass,unsharp=5:5:0.8,trim=duration={TOTAL},format=rgb24[v]")
rd = subprocess.Popen(["ffmpeg", "-v", "error", *sum((["-i", x] for x in IN), []), "-i", WOMAN, "-i", f"{WD}/alpha2.mkv",
                       "-filter_complex", ";".join(fc), "-map", "[v]", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                      stdout=subprocess.PIPE)

# ---------- captions ----------
FIX = {"hinterließt": "hinterließ", "Vapitis": "Wapitis", "Brunftszeit": "Brunftzeit"}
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
    if w == "ein" and c == "Teller": words[k][2] = "einen"
    if w == "Tausend" and c.startswith("Füßer"): words[k][2] = "Tausendfüßer"; words[k][1] = words[k + 1][1]; words[k + 1][2] = ""
    if w == "Vapiti" and c.startswith("Hirsch"): words[k][2] = "Wapiti-Hirsch"; words[k][1] = words[k + 1][1]; words[k + 1][2] = ""
    if w == "als" and c == "während" and words[k + 2][2] == "des":
        words[k + 1][2], words[k + 2][2] = "wären", "es"
    if w == "ihre" and c.startswith("Bier"): words[k][2] = "ihr"; words[k + 1][2] = "Revier."
    if w == "Y.": words[k][2] = ""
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
                       "-i", "-", "-i", WOMAN, "-i", HOOK, "-filter_complex", f"[2:a]atrim=0.5:5.7,asetpts=PTS-STARTPTS,atempo={5.20/4.20:.4f},volume=0.065,aresample=48000[h];[1:a]aresample=48000[v];[v][h]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]",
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
