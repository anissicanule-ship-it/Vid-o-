"""Frame renderer: subtitle removal, grading, zooms, countdown cards, German captions, callouts, HUD, outro."""
import os, sys, json, math, subprocess
D = os.path.dirname(os.path.abspath(__file__))
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC = f"{D}/src_clean.mp4"  # denoised + sharpened source
W, H, FPS = 720, 1280, 30
TL = json.load(open(f"{D}/timeline.json"))
TOTAL = TL["total"]
NF = int(round(TOTAL * FPS))
ONLY = None
if len(sys.argv) > 1:  # preview: render specific seconds to PNG
    ONLY = [float(x) for x in sys.argv[1:]]

FB = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
FX = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
_fc = {}
def font(p, s):
    k = (p, int(s))
    if k not in _fc:
        _fc[k] = ImageFont.truetype(p, int(s))
    return _fc[k]

def hexc(h, a=255):
    h = h.lstrip("#"); return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)

RANK = {6: "00d2ff", 5: "28e070", 4: "b04dff", 3: "ff8a00", 2: "ff3d5a"}
CARDS = TL["cards"]
CUTS = [0.0, 2.30, 3.03, 13.80, 14.63, 25.73, 26.57, 38.63, 39.37, 51.73, 52.40, 63.90]
CLIPS = [(0.0, 2.30)] + [(CUTS[i], CUTS[i + 1]) for i in range(2, len(CUTS) - 1, 2)]
CLIP_RANK = {1: 6, 2: 5, 3: 4, 4: 3, 5: 2}

# ---------------- easing ----------------
def clamp(x, a=0, b=1): return max(a, min(b, x))
def ease_out_back(x, s=1.9):
    x = clamp(x) - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def ease_out(x): x = clamp(x); return 1 - (1 - x) ** 3
def elastic(x):
    x = clamp(x)
    if x in (0, 1): return x
    return 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi) / 3) + 1

# ---------------- text helpers ----------------
def text_layer(txt, fp, size, fill=(255, 255, 255, 255), stroke=0, sfill=(0, 0, 0, 255), shadow=True, grad=None):
    f = font(fp, size)
    bb = f.getbbox(txt, stroke_width=stroke)
    pad = 24
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    org = (pad - bb[0], pad - bb[1])
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((org[0] + 4, org[1] + 6), txt, font=f, fill=(0, 0, 0, 170), stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(5)))
        d = ImageDraw.Draw(im)
    d.text(org, txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)
    if grad is not None:  # vertical gradient on the glyph fill only
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).text(org, txt, font=f, fill=255)
        g = np.zeros((h, w, 4), np.uint8)
        c1, c2 = np.array(grad[0][:3]), np.array(grad[1][:3])
        tt = np.linspace(0, 1, h)[:, None]
        g[..., :3] = (c1 * (1 - tt) + c2 * tt)[:, None, :].astype(np.uint8)
        g[..., 3] = np.array(m)
        im = Image.alpha_composite(im, Image.fromarray(g))
    return im

def paste_center(base, layer, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
    if scale <= 0.01 or alpha <= 0.01: return
    L = layer
    if scale != 1.0:
        L = L.resize((max(1, int(L.width * scale)), max(1, int(L.height * scale))), Image.BICUBIC)
    if rot:
        L = L.rotate(rot, resample=Image.BICUBIC, expand=True)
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

# ---------------- source video + subtitle removal ----------------
cap = cv2.VideoCapture(SRC)
SRC_N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
_cache = {}
_pos = [0]
_raw = [None]
def src_frame(idx):
    idx = min(idx, SRC_N - 1)
    if idx in _cache: return _cache[idx]
    if idx < _pos[0] or idx > _pos[0] + 120 or ONLY:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx); _pos[0] = idx
    f = _raw[0]
    while _pos[0] <= idx:
        ok, g = cap.read(); _pos[0] += 1
        if ok: f = g
    _raw[0] = f
    if f is None: f = np.zeros((852, 480, 3), np.uint8)
    f = remove_subs(f, idx)
    _cache.clear(); _cache[idx] = f
    return f

SY0, SY1 = 606, 690
def sub_mask(f):
    band = f[SY0:SY1]
    mn = band.min(axis=2); mx = band.max(axis=2)
    white = ((mn > 200) & (mx.astype(int) - mn < 40)).astype(np.uint8)
    dark = cv2.dilate((mx < 70).astype(np.uint8), np.ones((7, 7)))
    near = cv2.dilate(white & dark, np.ones((3, 3)))
    seed = near & white
    lab_n, lab, st, cen = cv2.connectedComponentsWithStats(white)
    keep = np.unique(lab[seed > 0]); keep = keep[keep > 0]
    small = [k for k in keep if st[k, cv2.CC_STAT_HEIGHT] <= 26 and st[k, cv2.CC_STAT_WIDTH] <= 40
             and st[k, cv2.CC_STAT_AREA] <= 400 and abs(cen[k][0] - 240) < 150]
    if not small:
        return np.zeros_like(white)
    # captions are one centred word: drop letters far from the word's cluster
    xs = np.array([cen[k][0] for k in small]); ys = np.array([cen[k][1] for k in small])
    my = np.median(ys)
    small = [k for k, y in zip(small, ys) if abs(y - my) < 12]
    if not small:
        return np.zeros_like(white)
    xs = np.array([cen[k][0] for k in small])
    if abs((xs.min() + xs.max()) / 2 - 240) > 40 and len(small) < 3:
        return np.zeros_like(white)
    m = np.isin(lab, small).astype(np.uint8)
    # letters merged with something big (e.g. road marking): keep only the part at letter height
    x0, x1 = int(xs.min()) - 30, int(xs.max()) + 30
    y0, y1 = int(my) - 13, int(my) + 13
    big = [k for k in keep if k not in small]
    if big:
        bm = np.isin(lab, big).astype(np.uint8)
        clip = np.zeros_like(bm); clip[max(0, y0):y1, max(0, x0):x1] = 1
        m |= bm & clip
    return m

# pass 1: subtitle masks of every frame (words fade in/out over a few frames,
# so each frame is cleaned with the union of its neighbours' masks)
_mcap = cv2.VideoCapture(SRC); MASKS = []
while True:
    ok, g = _mcap.read()
    if not ok: break
    MASKS.append(sub_mask(g))
MASKS = np.array(MASKS)
_cur = [0]

def remove_subs(f, idx=None):
    if idx is None: idx = _cur[0]
    cur = MASKS[idx]
    a, b = max(0, idx - 4), min(len(MASKS), idx + 5)
    nb = MASKS[a:b]
    # use neighbours only while a word is fading (current mask much weaker than neighbours)
    if cur.sum() < 0.6 * nb.reshape(len(nb), -1).sum(1).max():
        m = MASKS[max(0, idx - 2):min(len(MASKS), idx + 3)].max(axis=0)
    else:
        m = cur
    if m.sum() == 0: return f
    # include the dark drop-shadow / outline around the letters
    g = cv2.cvtColor(f[SY0:SY1], cv2.COLOR_BGR2GRAY).astype(np.int16)
    bg = cv2.medianBlur(f[SY0:SY1], 31); bg = cv2.cvtColor(bg, cv2.COLOR_BGR2GRAY).astype(np.int16)
    ring = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    shadow = ((g < bg - 18) & (ring > 0)).astype(np.uint8)
    mm = (m | shadow) * 255
    mm = cv2.dilate(mm, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    full = np.zeros(f.shape[:2], np.uint8); full[SY0:SY1] = mm
    out = cv2.inpaint(f, full, 5, cv2.INPAINT_TELEA)
    # re-texture the filled area with grain matching the surrounding detail level
    band = f[SY0:SY1].astype(np.float32)
    hp = band - cv2.GaussianBlur(band, (0, 0), 2)
    near = cv2.dilate(mm, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    known = (mm == 0) & (near > 0)
    sd = float(np.median(np.abs(hp[known]))) * 1.4 if known.any() else 0.0
    rng = np.random.default_rng(idx)
    noise = cv2.GaussianBlur(rng.standard_normal(band.shape[:2]).astype(np.float32), (0, 0), 0.8)
    noise = noise / (noise.std() + 1e-6) * sd * 0.7
    soft = cv2.GaussianBlur(mm.astype(np.float32) / 255, (0, 0), 2)[..., None]
    ob = out[SY0:SY1].astype(np.float32) + noise[..., None] * soft
    out[SY0:SY1] = np.clip(ob, 0, 255).astype(np.uint8)
    return out

# ---------------- grading ----------------
VIG = None
def grade(img):
    global VIG
    x = img.astype(np.float32) / 255
    x = np.clip((x - 0.5) * 1.08 + 0.5 + 0.01, 0, 1)
    g = x.mean(axis=2, keepdims=True)
    x = np.clip(g + (x - g) * 1.22, 0, 1)
    if VIG is None:
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.sqrt(((xx - W / 2) / (W * .75)) ** 2 + ((yy - H / 2) / (H * .75)) ** 2)
        VIG = (1 - 0.45 * np.clip(r - 0.35, 0, 1) ** 1.5)[..., None].astype(np.float32)
    return (x * VIG * 255).astype(np.uint8)

def video_frame(t):
    """returns RGB np (H,W,3) with zoom/shake."""
    ci = max(i for i, (a, b) in enumerate(CLIPS) if t >= a - 1e-6) if t < CLIPS[-1][1] else len(CLIPS) - 1
    a, b = CLIPS[ci]
    tt = min(t, 63.86)
    f = src_frame(int(tt * FPS))
    f = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
    p = clamp((tt - a) / max(0.1, b - a))
    z = 1.03 + 0.06 * p + 0.12 * math.exp(-(tt - a) / 0.12) * (1 if ci > 0 else 0)
    sx = sy = 0
    for c in CARDS:  # shake right after cards
        dt = t - c["e"]
        if 0 <= dt < 0.35:
            k = (1 - dt / 0.35) * 9
            sx += k * math.sin(dt * 90); sy += k * math.cos(dt * 77)
    for co in TL["callouts"]:
        dt = t - co["s"]
        if 0 <= dt < 0.2:
            k = (1 - dt / 0.2) * 4; sx += k * math.sin(dt * 120)
    sc = W / 480 * z
    M = np.array([[sc, 0, W / 2 - 240 * sc + sx], [0, sc, H / 2 - 426 * sc + sy]], np.float32)
    out = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    return grade(out)

# ---------------- countdown card ----------------
RAYS = {}
def rays(color):
    if color not in RAYS:
        S = 1900; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        c = S / 2
        for k in range(18):
            a0 = math.radians(k * 20); a1 = math.radians(k * 20 + 9)
            d.polygon([(c, c), (c + S * math.cos(a0), c + S * math.sin(a0)), (c + S * math.cos(a1), c + S * math.sin(a1))], fill=hexc(color, 38))
        RAYS[color] = im
    return RAYS[color]

def card_frame(c, t):
    lt = t - c["s"]; dur = c["e"] - c["s"]; col = RANK[c["n"]]; C = hexc(col)
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt((xx - W / 2) ** 2 + (yy - H * .45) ** 2) / (H * .7)
    base = np.array(C[:3], np.float32) * 0.55
    bg = (base[None, None, :] * np.clip(1 - r, 0, 1)[..., None] ** 1.6 + np.array([8, 8, 14])).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(bg).convert("RGBA")
    R = rays(col).rotate(lt * 40, resample=Image.BILINEAR)
    im.alpha_composite(R, (int(W / 2 - R.width / 2), int(H * .45 - R.height / 2)))
    cx, cy = W / 2, H * 0.45
    # ring sweep
    d = ImageDraw.Draw(im)
    ang = 360 * ease_out(lt / 0.55)
    rr = 255 * ease_out_back(lt / 0.3, 1.2)
    if rr > 5:
        d.arc((cx - rr, cy - rr, cx + rr, cy + rr), -90, -90 + ang, fill=(255, 255, 255, 235), width=14)
        d.arc((cx - rr - 26, cy - rr - 26, cx + rr + 26, cy + rr + 26), 90, 90 + ang * 0.7, fill=hexc(col, 200), width=5)
    # particles
    rng = np.random.default_rng(c["n"])
    pt = lt - 0.08
    if pt > 0:
        for k in range(36):
            a = rng.uniform(0, 2 * math.pi); sp = rng.uniform(300, 900); sz = rng.uniform(5, 14)
            dist = sp * (1 - math.exp(-pt * 3.2)) * 0.9 + 90
            px, py = cx + dist * math.cos(a), cy + dist * math.sin(a)
            al = int(255 * clamp(1 - pt / 0.75))
            colp = (255, 255, 255, al) if k % 3 == 0 else hexc(col, al)
            d.ellipse((px - sz, py - sz, px + sz, py + sz), fill=colp)
    # paws marching at bottom
    for k in range(5):
        pa = clamp((lt - 0.1 - k * 0.07) / 0.15)
        if pa > 0:
            pw = paw(46, (255, 255, 255, int(150 * pa)))
            paste_center(im, pw, 150 + k * 105, H * 0.93 + (12 if k % 2 else -12), rot=-15 if k % 2 else 15)
    # number
    s = 0.35 + 0.65 * elastic(lt / 0.5) if lt < 0.5 else 1 + 0.03 * (lt - 0.5)
    num = text_layer(str(c["n"]), FB, 360, stroke=10, sfill=(0, 0, 0, 255), grad=((255, 255, 255, 255), C))
    out_k = clamp((lt - (dur - 0.14)) / 0.14)
    paste_center(im, num, cx, cy, scale=s * (1 + 0.8 * out_k), alpha=1 - out_k)
    # "PLATZ" over number
    pl = text_layer("NUMMER", FB, 70, stroke=6)
    paste_center(im, pl, cx, cy - 330 + 40 * (1 - ease_out_back(lt / 0.3)), scale=ease_out_back(lt / 0.25), alpha=1 - out_k)
    # label pill
    lab = text_layer(c["label"], FB, 44, stroke=0, shadow=False)
    pk = ease_out_back((lt - 0.12) / 0.3)
    if pk > 0:
        P = pill(lab.width + 10, 92, (255, 255, 255, 255), outline=C, ow=6)
        lab2 = text_layer(c["label"], FB, 44, fill=(15, 15, 20, 255), shadow=False)
        P.alpha_composite(lab2, (int(P.width / 2 - lab2.width / 2), int(P.height / 2 - lab2.height / 2)))
        paste_center(im, P, cx, cy + 340 + 80 * (1 - pk), scale=0.6 + 0.4 * pk, alpha=clamp(pk) * (1 - out_k))
    # flash in/out
    fl = max(clamp(1 - lt / 0.12), clamp((lt - (dur - 0.06)) / 0.06))
    if fl > 0:
        im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * fl * 0.9))))
    return im

# ---------------- captions ----------------
def build_groups():
    words = [w for w in TL["words"] if w["kind"] == "t" or True]
    groups = []; cur = []
    for w in words:
        txt = w["w"]
        if cur and (len(cur) >= 3 or sum(len(x["w"]) for x in cur) + len(txt) > 17 or w["seg"] != cur[-1]["seg"]):
            groups.append(cur); cur = []
        cur.append(w)
        if txt[-1] in ",.!?":
            groups.append(cur); cur = []
    if cur: groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        s = g[0]["s"]; e = g[-1]["e"] + 0.12
        if i + 1 < len(groups): e = min(max(e, groups[i + 1][0]["s"] - 0.25 if groups[i + 1][0]["s"] - e < 0.35 else e), groups[i + 1][0]["s"])
        out.append((s, e, g))
    return out
GROUPS = build_groups()
NUMW = {"sechs!", "fünf!", "vier!", "drei!", "zwei!", "zwei", "beide", "Nummer"}

def caption_layer(t):
    for (s, e, g) in GROUPS:
        if s <= t < e: break
    else: return None, None
    in_card = any(c["s"] <= t < c["e"] for c in CARDS)
    lt = t - s
    size = 42
    parts = []
    act = max([k for k, w in enumerate(g) if w["s"] <= t] or [0])
    for k, w in enumerate(g):
        txt = w["w"].upper()
        active = k == act
        isnum = w["w"] in NUMW
        col = (255, 225, 40, 255) if active else (255, 255, 255, 255)
        if isnum: col = (255, 70, 90, 255) if not active else (255, 225, 40, 255)
        L = text_layer(txt, FB, size * (1.12 if active else 1.0), fill=col, stroke=5)
        parts.append(L)
    gap = -24
    tw = sum(p.width for p in parts) + gap * (len(parts) - 1)
    th = max(p.height for p in parts)
    lay = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); x = 0
    for p in parts:
        lay.alpha_composite(p, (x, (th - p.height) // 2)); x += p.width + gap
    if lay.width > 420:
        k = 420 / lay.width; lay = lay.resize((int(lay.width * k), int(lay.height * k)), Image.BICUBIC)
    sc = 0.7 + 0.3 * ease_out_back(lt / 0.16, 2.2)
    return lay, (sc, in_card)

# ---------------- HUD ----------------
def hud(im, t):
    ci = None
    for i, (a, b) in enumerate(CLIPS):
        if a <= t < b: ci = i
    if t >= 63.9 or ci is None or ci == 0: return
    n = CLIP_RANK[ci]; col = RANK[n]; a, b = CLIPS[ci]
    k = ease_out_back((t - a - 0.15) / 0.35)
    if k <= 0: return
    label = next(c["label"] for c in CARDS if c["n"] == n)
    badge = Image.new("RGBA", (120, 120), (0, 0, 0, 0)); d = ImageDraw.Draw(badge)
    d.ellipse((6, 6, 114, 114), fill=(255, 255, 255, 255)); d.ellipse((14, 14, 106, 106), fill=hexc(col))
    nl = text_layer(f"#{n}", FB, 46, stroke=3, shadow=False)
    badge.alpha_composite(nl, (60 - nl.width // 2, 60 - nl.height // 2))
    paste_center(im, badge, 80, 120, scale=k, rot=10 * (1 - k))
    lab = text_layer(label, FB, 32, fill=(255, 255, 255, 255), shadow=False)
    P = pill(lab.width - 10, 64, (12, 12, 18, 200))
    P.alpha_composite(lab, (P.width // 2 - lab.width // 2, P.height // 2 - lab.height // 2 - 1))
    paste_center(im, P, 150 + P.width / 2 - 20 * (1 - clamp(k)), 120, alpha=clamp(k))
    # countdown chips 6..2 (top right column)
    for j, m in enumerate([6, 5, 4, 3, 2]):
        x = W - 46; y = 300 + j * 58
        d2 = ImageDraw.Draw(im)
        if m == n:
            d2.ellipse((x - 24, y - 24, x + 24, y + 24), fill=hexc(RANK[m]), outline=(255, 255, 255, 255), width=4)
            tl = text_layer(str(m), FB, 28, stroke=0, shadow=False)
        else:
            done = m > n
            d2.ellipse((x - 17, y - 17, x + 17, y + 17), fill=(255, 255, 255, 70 if not done else 150))
            tl = text_layer(str(m), FB, 20, fill=(20, 20, 20, 255) if done else (255, 255, 255, 200), shadow=False)
        paste_center(im, tl, x, y)
    # progress bar of current segment
    p = clamp((t - a) / (b - a))
    d3 = ImageDraw.Draw(im)
    d3.rounded_rectangle((30, H - 26, W - 30, H - 18), radius=4, fill=(255, 255, 255, 60))
    d3.rounded_rectangle((30, H - 26, 30 + (W - 60) * p, H - 18), radius=4, fill=hexc(col, 230))

def callouts(im, t):
    for i, co in enumerate(TL["callouts"]):
        e = co["e"]
        for c in CARDS:
            if co["s"] < c["s"] < e: e = c["s"] - 0.15
        if not (co["s"] <= t < e): continue
        lt = t - co["s"]; dur = e - co["s"]
        k = ease_out_back(lt / 0.22, 2.5); out = clamp((lt - (dur - 0.15)) / 0.15)
        txt = text_layer(co["text"], FB, 60, fill=(255, 255, 255, 255) if co["color"] != "ffffff" else (20, 20, 20, 255), shadow=False)
        P = pill(txt.width + 20, 104, hexc(co["color"]), outline=(255, 255, 255, 255), ow=7)
        P.alpha_composite(txt, (P.width // 2 - txt.width // 2, P.height // 2 - txt.height // 2))
        shadow = Image.new("RGBA", (P.width + 40, P.height + 40), (0, 0, 0, 0))
        shadow.alpha_composite(P.getchannel("A").point(lambda v: v * 0.5).convert("L").point(lambda v: v).convert("RGBA").getchannel("A").convert("RGBA"), (20, 26))
        S = Image.new("RGBA", shadow.size, (0, 0, 0, 0)); S.putalpha(shadow.getchannel("R").point(lambda v: int(v * .55)))
        S = S.filter(ImageFilter.GaussianBlur(8)); S.alpha_composite(P, (20, 20))
        rot = (-6 if i % 2 else 6) + 3 * math.sin(lt * 6)
        cy = 400 + 10 * math.sin(lt * 4)
        paste_center(im, S, W / 2, cy, scale=k * (1 - 0.5 * out), alpha=1 - out, rot=rot)
        # burst lines
        if lt < 0.4:
            d = ImageDraw.Draw(im); q = lt / 0.4
            for j in range(10):
                a = j * 2 * math.pi / 10 + 0.3
                r1 = 120 + 260 * ease_out(q); r2 = r1 + 40 * (1 - q)
                d.line((W / 2 + r1 * math.cos(a), cy + r1 * .55 * math.sin(a), W / 2 + r2 * math.cos(a), cy + r2 * .55 * math.sin(a)), fill=hexc(co["color"], int(255 * (1 - q))), width=7)

def intro(im, t):
    if t >= 2.3: return
    lines = [("DIE VERRÜCKTESTEN", 56, (255, 255, 255, 255), 0.05), ("TIERMOMENTE", 84, None, 0.35), ("VOR DER KAMERA", 44, (255, 225, 40, 255), 0.75)]
    y = 330
    out = clamp((t - 2.05) / 0.25)
    for txt, sz, col, t0 in lines:
        k = ease_out_back((t - t0) / 0.3, 2.2)
        if col is None:
            L = text_layer(txt, FB, sz, stroke=8, grad=((255, 240, 120, 255), (255, 110, 30, 255)))
        else:
            L = text_layer(txt, FB, sz, fill=col, stroke=7)
        if k > 0: paste_center(im, L, W / 2, y + 30 * (1 - clamp(k)), scale=min(k * (1 + 0.04 * t) * (1 + out * .6), (W - 30) / L.width * max(k, 0.01)), alpha=clamp(k) * (1 - out))
        y += sz + 40
    for j, (px, py, rot) in enumerate([(120, 250, -20), (600, 560, 25), (140, 640, 15), (590, 230, -10)]):
        k = ease_out_back((t - 0.2 - j * 0.15) / 0.3)
        if k > 0: paste_center(im, paw(70, (255, 255, 255, 200)), px, py, scale=k * (1 - out), rot=rot + 8 * math.sin(t * 5 + j))
    # top tag
    tag = text_layer("TOP 6", FB, 40, fill=(15, 15, 20, 255), shadow=False)
    P = pill(tag.width + 10, 70, (255, 225, 40, 255))
    P.alpha_composite(tag, (P.width // 2 - tag.width // 2, P.height // 2 - tag.height // 2))
    k = ease_out_back(t / 0.3)
    paste_center(im, P, W / 2, 180, scale=k * (1 - out), rot=-4)

LAST = None
def outro_frame(t):
    global LAST
    if LAST is None:
        f = cv2.cvtColor(src_frame(int(63.4 * FPS)), cv2.COLOR_BGR2RGB)
        f = cv2.resize(f, (W, H)); f = cv2.GaussianBlur(f, (0, 0), 18)
        LAST = (f * 0.45).astype(np.uint8)
    lt = t - 63.9
    im = Image.fromarray(LAST).convert("RGBA")
    k1 = ease_out_back(lt / 0.35, 2); k2 = ease_out_back((lt - 0.25) / 0.35, 2); k3 = ease_out_back((lt - 0.55) / 0.35, 2)
    paste_center(im, text_layer("WELCHER MOMENT", FB, 62, stroke=7), W / 2, 470, scale=k1)
    paste_center(im, text_layer("WAR DEIN FAVORIT?", FB, 62, stroke=7, grad=((255, 240, 120, 255), (255, 110, 30, 255))), W / 2, 550, scale=k2)
    sub = text_layer("Schreib's in die Kommentare!", FX, 40, fill=(255, 255, 255, 255), stroke=4)
    paste_center(im, sub, W / 2, 650, scale=k3)
    # bouncing arrow
    if lt > 0.7:
        d = ImageDraw.Draw(im); yb = 760 + 18 * abs(math.sin((lt - 0.7) * 6))
        d.polygon([(W / 2 - 40, yb), (W / 2 + 40, yb), (W / 2, yb + 50)], fill=(255, 225, 40, 255))
        d.rectangle((W / 2 - 14, yb - 50, W / 2 + 14, yb), fill=(255, 225, 40, 255))
    k4 = ease_out_back((lt - 0.9) / 0.35, 2)
    if k4 > 0:
        fl = text_layer("FOLGEN FÜR MEHR", FB, 42, fill=(255, 255, 255, 255), shadow=False)
        P = pill(fl.width + 30, 96, (255, 61, 90, 255), outline=(255, 255, 255, 255), ow=5)
        P.alpha_composite(fl, (P.width // 2 - fl.width // 2, P.height // 2 - fl.height // 2))
        paste_center(im, P, W / 2, 960, scale=k4 * (1 + 0.04 * math.sin(lt * 8)))
    for j in range(6):
        k = ease_out_back((lt - 0.1 * j) / 0.3)
        if k > 0: paste_center(im, paw(54, (255, 255, 255, 120)), 90 + j * 108, 1130 + (10 if j % 2 else -10), scale=k, rot=-15 if j % 2 else 15)
    fin = clamp((lt - 2.2) / 0.3)
    if fin > 0: im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * fin))))
    return im

def render(fi):
    t = fi / FPS
    if t >= 63.9:
        return outro_frame(t)
    card = next((c for c in CARDS if c["s"] <= t < c["e"]), None)
    if card:
        im = card_frame(card, t)
    else:
        im = Image.fromarray(video_frame(t)).convert("RGBA")
        hud(im, t); intro(im, t); callouts(im, t)
        # quick white flash right after card
        for c in CARDS:
            dt = t - c["e"]
            if 0 <= dt < 0.1: im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(200 * (1 - dt / 0.1)))))
    cap_l, info = caption_layer(t)
    if cap_l is not None:
        sc, in_card = info
        # small captions, bottom-right (bottom-left kept free)
        cy = 950 if not in_card else 1050
        paste_center(im, cap_l, W - 22 - cap_l.width * sc / 2, cy, scale=sc)
    return im

if ONLY:
    for s in ONLY:
        fi = int(s * FPS)
        if s < 63.9:
            cap.set(cv2.CAP_PROP_POS_FRAMES, min(fi, SRC_N - 1)); _cache.clear()
            ok, f = cap.read(); _cache[min(fi, SRC_N - 1)] = remove_subs(f, min(fi, SRC_N - 1))
        render(fi).convert("RGB").save(f"{D}/prev/p_{s:05.2f}.png")
    sys.exit()

ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                       "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", f"{D}/video_noaudio.mp4"],
                      stdin=subprocess.PIPE)
for fi in range(NF):
    ff.stdin.write(render(fi).convert("RGB").tobytes())
    if fi % 150 == 0: print(fi, "/", NF, flush=True)
ff.stdin.close(); ff.wait()
print("ok")
