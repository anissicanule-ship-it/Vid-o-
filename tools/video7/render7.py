"""Video 7: hook + five countdown clips, all mirrored, burned-in captions removed, framed clip cropped,
colour/sharpness boost; cut to the woman's narration with "Nummer" cards. Woman matted bottom-left, captions right."""
import sys, json, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont

U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
IN = [f"{U}/1833aee6-2_5244894382611542038.mp4",  # 0 hook: woman on the fish
      f"{U}/cc2a43b0-2_5244894382611542003.mp4",  # 1 monkey steals the bag
      f"{U}/00e91ec0-2_5395640089659351245.mp4",  # 2 man in monkey costume
      f"{U}/eb3cf104-2_5244894382611542010.mp4",  # 3 dog at the picnic
      f"{U}/57ac2192-2_5244894382611542012.mp4",  # 4 orangutan (inside a decorative frame)
      f"{U}/02e7953e-2_5244894382611542016.mp4"]  # 5 dancer and python
WOMAN = f"{U}/aa4e02e9-lv_0_20261209200138.mp4"
HOOK = IN[0]
# per-source clean-up before scaling: burned-in text removed, decorative frame cropped away
PRE = {2: "delogo=x=150:y=838:w=420:h=68:enable='lt(t,6.6)'",
       3: "crop=590:1048:65:232",  # caption sits at the top: crop it away
       4: "crop=544:968:88:172",
       5: "delogo=x=388:y=2:w=284:h=72,delogo=x=134:y=804:w=482:h=92"}
GRADE = "eq=saturation=1.2:contrast=1.06:brightness=0.01"
WD = sys.argv[1]
OUT = sys.argv[2]
W, H, FPS = 1080, 1920, 30
TOTAL = 78.30

# (src, src_start, src_end, out_start, out_end)
# (input, src_start, src_end, out_start, out_end, card)
SEGS = [
    (0, 0.00, 7.00, 0.00, 3.95, None),    # hook, whole clip
    (3, 0.00, 0, 3.95, 4.60, "5"),
    (3, 0.00, 7.15, 4.60, 14.15, None),   # picnic
    (1, 0.00, 0, 14.15, 14.80, "4"),
    (1, 0.00, 8.15, 14.80, 24.75, None),  # bag thief
    (2, 0.00, 0, 24.75, 25.70, "3"),
    (2, 0.00, 15.05, 25.70, 39.90, None), # costume prank
    (5, 0.00, 0, 39.90, 40.60, "2"),
    (5, 0.00, 15.10, 40.60, 56.50, None), # python
    (4, 2.00, 0, 56.50, 57.10, "1"),
    (4, 2.00, 28.00, 57.10, TOTAL, None), # orangutan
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
    fc.append(f"[{s}:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{k:.5f},fps={FPS},"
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
FIX = {"Affenhaar": "Affenart", "Orang": "Orang"}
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
                       "-i", "-", "-i", WOMAN, "-i", HOOK, "-filter_complex", f"[2:a]atempo={7.00/3.95:.4f},volume=0.05,aresample=48000[h];[1:a]aresample=48000[v];[v][h]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]",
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
