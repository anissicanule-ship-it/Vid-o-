"""Renderer for video #4 (plain edit): mirrored footage retimed to the voiceover, static number
cards and static right-side captions. No zooms, shakes, flashes, pop-ups or HUD."""
import os, sys, json, math, subprocess
D = os.path.dirname(os.path.abspath(__file__))
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC = f"{D}/src_clean.mp4"
W, H, FPS = 1080, 1920, 30          # rendered directly at full HD
TL = json.load(open(f"{D}/tl4.json"))
TOTAL = TL["total"]; NF = int(round(TOTAL * FPS))
CARDS, SEGS = TL["cards"], TL["segs"]
ONLY = [float(x) for x in sys.argv[1:]] if len(sys.argv) > 1 else None
RANK = {5: "28e070", 4: "b04dff", 3: "ff8a00", 2: "00d2ff", 1: "ff3d5a"}
HI = (170, 255, 60, 255)       # caption highlight: lime green
NUMC = (255, 150, 40, 255)    # "Nummer X": orange
K = W / 720                          # layout scale vs. the 720-wide designs
FB = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
FX = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
_fc = {}
def font(p, s):
    k = (p, int(s))
    if k not in _fc: _fc[k] = ImageFont.truetype(p, int(s))
    return _fc[k]
def hexc(h, a=255):
    h = h.lstrip("#"); return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)
def clamp(x, a=0, b=1): return max(a, min(b, x))
def ease_out_back(x, s=1.9):
    x = clamp(x) - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def ease_out(x): x = clamp(x); return 1 - (1 - x) ** 3
def ease_io(x): x = clamp(x); return x * x * (3 - 2 * x)
def elastic(x):
    x = clamp(x)
    if x in (0, 1): return x
    return 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi) / 3) + 1

def text_layer(txt, fp, size, fill=(255, 255, 255, 255), stroke=0, sfill=(0, 0, 0, 255), shadow=True, grad=None):
    f = font(fp, size); bb = f.getbbox(txt, stroke_width=stroke); pad = 24
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); org = (pad - bb[0], pad - bb[1])
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((org[0] + 4, org[1] + 6), txt, font=f, fill=(0, 0, 0, 170), stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(5)))
    ImageDraw.Draw(im).text(org, txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)
    if grad is not None:
        m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).text(org, txt, font=f, fill=255)
        g = np.zeros((h, w, 4), np.uint8); c1, c2 = np.array(grad[0][:3]), np.array(grad[1][:3])
        tt = np.linspace(0, 1, h)[:, None]
        g[..., :3] = (c1 * (1 - tt) + c2 * tt)[:, None, :].astype(np.uint8); g[..., 3] = np.array(m)
        im = Image.alpha_composite(im, Image.fromarray(g))
    return im

def paste_center(base, layer, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    if scale <= 0.01 or alpha <= 0.01: return
    L = layer
    if scale != 1.0: L = L.resize((max(1, int(L.width * scale)), max(1, int(L.height * scale))), Image.BICUBIC)
    if rot: L = L.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        a = L.getchannel("A").point(lambda v: int(v * alpha)); L = L.copy(); L.putalpha(a)
    base.alpha_composite(L, (int(cx - L.width / 2), int(cy - L.height / 2)))

def paw(size, color):
    s = size; im = Image.new("RGBA", (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((s * .25, s * .45, s * .75, s * .92), fill=color)
    for (x, y) in [(.12, .32), (.33, .12), (.57, .12), (.78, .32)]:
        d.ellipse((s * x, s * y, s * (x + .17), s * (y + .22)), fill=color)
    return im

def pill(w, h, color, outline=None, ow=0):
    im = Image.new("RGBA", (w + 2 * ow + 4, h + 2 * ow + 4), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if outline: d.rounded_rectangle((0, 0, w + 2 * ow, h + 2 * ow), radius=(h + 2 * ow) // 2, fill=outline)
    d.rounded_rectangle((ow, ow, w + ow, h + ow), radius=h // 2, fill=color)
    return im


cap = cv2.VideoCapture(SRC); SFPS = cap.get(cv2.CAP_PROP_FPS) or 30
FR = []
while True:
    ok, g = cap.read()
    if not ok: break
    FR.append(cv2.flip(cv2.cvtColor(g, cv2.COLOR_BGR2RGB), 1))   # mirror effect
SH, SW = FR[0].shape[:2]
def src_at(ts):
    x = clamp(ts * SFPS, 0, len(FR) - 1); i = int(x); fr = x - i
    if fr < 0.02 or i + 1 >= len(FR): return FR[i]
    return cv2.addWeighted(FR[i], 1 - fr, FR[i + 1], fr, 0)   # smooth slow motion

VIG = None
def grade(img):
    global VIG
    x = img.astype(np.float32) / 255
    x = np.clip((x - 0.5) * 1.06 + 0.5 + 0.01, 0, 1)
    g = x.mean(axis=2, keepdims=True); x = np.clip(g + (x - g) * 1.15, 0, 1)
    if VIG is None:
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.sqrt(((xx - W / 2) / (W * .75)) ** 2 + ((yy - H / 2) / (H * .75)) ** 2)
        VIG = (1 - 0.35 * np.clip(r - 0.4, 0, 1) ** 1.5)[..., None].astype(np.float32)
    return (x * VIG * 255).astype(np.uint8)

def video_frame(t, sg):
    p = (t - sg["a"]) / (sg["b"] - sg["a"])
    f = src_at(sg["s0"] + p * (sg["s1"] - sg["s0"]))
    # fill the 9:16 frame (cover), Lanczos upscale
    sc = max(W / SW, H / SH)
    f = cv2.resize(f, (int(round(SW * sc)), int(round(SH * sc))), interpolation=cv2.INTER_LANCZOS4)
    y0 = (f.shape[0] - H) // 2; x0 = (f.shape[1] - W) // 2
    return grade(f[y0:y0 + H, x0:x0 + W])

CARD_CACHE = {}
def card_frame(c):
    if c["n"] in CARD_CACHE: return CARD_CACHE[c["n"]]
    col = RANK[c["n"]]; C = hexc(col)
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt((xx - W / 2) ** 2 + (yy - H * .45) ** 2) / (H * .7)
    base = np.array(C[:3], np.float32) * 0.55
    bg = (base[None, None, :] * np.clip(1 - r, 0, 1)[..., None] ** 1.6 + np.array([8, 8, 14])).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(bg).convert("RGBA"); d = ImageDraw.Draw(im)
    cx, cy = W / 2, H * 0.45; rr = 255 * K
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(255, 255, 255, 235), width=int(14 * K))
    paste_center(im, text_layer(str(c["n"]), FB, 360 * K, stroke=int(10 * K), grad=((255, 255, 255, 255), C)), cx, cy)
    paste_center(im, text_layer("NUMMER", FB, 70 * K, stroke=int(6 * K)), cx, cy - 330 * K)
    lab = text_layer(c["label"], FB, 44 * K, fill=(15, 15, 20, 255), shadow=False)
    P = pill(lab.width + int(10 * K), int(92 * K), (255, 255, 255, 255), outline=C, ow=int(6 * K))
    P.alpha_composite(lab, (int(P.width / 2 - lab.width / 2), int(P.height / 2 - lab.height / 2)))
    paste_center(im, P, cx, cy + 340 * K)
    CARD_CACHE[c["n"]] = im
    return im

def build_groups():
    groups = []; cur = []
    for w in TL["words"]:
        txt = w["w"]
        if cur and (len(cur) >= 3 or sum(len(x["w"]) for x in cur) + len(txt) > 17 or w["seg"] != cur[-1]["seg"]):
            groups.append(cur); cur = []
        cur.append(w)
        if txt[-1] in ",.!?:": groups.append(cur); cur = []
    if cur: groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        s = g[0]["s"]; e = g[-1]["e"] + 0.12
        if i + 1 < len(groups):
            n0 = groups[i + 1][0]["s"]
            e = min(max(e, n0 - 0.25 if n0 - e < 0.35 else e), n0)
        out.append((s, e, g))
    return out
GROUPS = build_groups()

def caption_layer(t):
    for (s, e, g) in GROUPS:
        if s <= t < e: break
    else: return None
    act = max([k for k, w in enumerate(g) if w["s"] <= t] or [0])
    parts = []
    for k, w in enumerate(g):
        col = HI if k == act else (255, 255, 255, 255)
        if w["kind"] == "n" and k != act: col = NUMC
        parts.append(text_layer(w["w"].upper(), FB, 42 * K, fill=col, stroke=int(5 * K)))
    gap = int(-24 * K)
    tw = sum(p.width for p in parts) + gap * (len(parts) - 1); th = max(p.height for p in parts)
    lay = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); x = 0
    for p in parts:
        lay.alpha_composite(p, (x, (th - p.height) // 2)); x += p.width + gap
    mw = 470 * K
    if lay.width > mw:
        k = mw / lay.width; lay = lay.resize((int(lay.width * k), int(lay.height * k)), Image.BICUBIC)
    return lay

def render(fi):
    t = fi / FPS
    card = next((c for c in CARDS if c["s"] <= t < c["e"]), None)
    if card:
        im = card_frame(card).copy()
    else:
        sg = next((s for s in SEGS if s["a"] <= t < s["b"]), SEGS[-1])
        im = Image.fromarray(video_frame(t, sg)).convert("RGBA")
    cl = caption_layer(t)
    if cl is not None:   # static captions, right side, between centre and bottom
        paste_center(im, cl, W - 22 * K - cl.width / 2, (1050 if card else 950) * K)
    return im

if ONLY:
    os.makedirs(f"{D}/prev", exist_ok=True)
    for s in ONLY: render(int(round(s * FPS))).convert("RGB").save(f"{D}/prev/p_{s:05.2f}.png")
    sys.exit()
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                       "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", f"{D}/video4_noaudio.mp4"],
                      stdin=subprocess.PIPE)
for fi in range(NF):
    ff.stdin.write(render(fi).convert("RGB").tobytes())
    if fi % 300 == 0: print(fi, "/", NF, flush=True)
ff.stdin.close(); ff.wait()
print("ok")
