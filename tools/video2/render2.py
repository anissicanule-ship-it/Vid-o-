"""Renderer for video #2: retimed footage (voiceover = master clock), intro teaser, countdown cards,
REPLAY slow-motion, small right-side captions, callouts, HUD, outro."""
import os, sys, json, math, subprocess
D = os.path.dirname(os.path.abspath(__file__))
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC = f"{D}/src_clean.mp4"
W, H, FPS = 720, 1280, 30
TL = json.load(open(f"{D}/tl2.json"))
TOTAL, OUTRO = TL["total"], TL["outro"]
NF = int(round(TOTAL * FPS))
CARDS, SEGS, CALLOUTS = TL["cards"], TL["segs"], TL["callouts"]
ONLY = [float(x) for x in sys.argv[1:]] if len(sys.argv) > 1 else None
RANK = {3: "ff8a00", 2: "00d2ff", 1: "ffc800"}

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

# ---------------- source: whole clip in memory, frame blending for slow motion ----------------
cap = cv2.VideoCapture(SRC); SFPS = cap.get(cv2.CAP_PROP_FPS) or 25
FR = []
while True:
    ok, g = cap.read()
    if not ok: break
    FR.append(cv2.cvtColor(g, cv2.COLOR_BGR2RGB))
SH, SW = FR[0].shape[:2]
def src_at(ts, blend):
    x = clamp(ts * SFPS, 0, len(FR) - 1); i = int(x); fr = x - i
    if not blend or fr < 0.02 or i + 1 >= len(FR): return FR[i]
    return cv2.addWeighted(FR[i], 1 - fr, FR[i + 1], fr, 0)

VIG = None
def grade(img):
    global VIG
    x = img.astype(np.float32) / 255
    x = np.clip((x - 0.5) * 1.08 + 0.5 + 0.01, 0, 1)
    g = x.mean(axis=2, keepdims=True); x = np.clip(g + (x - g) * 1.2, 0, 1)
    if VIG is None:
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.sqrt(((xx - W / 2) / (W * .75)) ** 2 + ((yy - H / 2) / (H * .75)) ** 2)
        VIG = (1 - 0.45 * np.clip(r - 0.35, 0, 1) ** 1.5)[..., None].astype(np.float32)
    return (x * VIG * 255).astype(np.uint8)

def seg_at(t):
    return next((s for s in SEGS if s["a"] <= t < s["b"]), None)

def video_frame(t, sg):
    p = (t - sg["a"]) / (sg["b"] - sg["a"])
    ts = sg["s0"] + p * (sg["s1"] - sg["s0"])
    rep = sg.get("replay", False)
    f = src_at(ts, rep)
    z = 1.03 + 0.05 * p
    cx, cy = SW / 2, SH / 2
    if rep:  # push-in towards the subject
        zz = 1 + (sg["zoom"] - 1) * ease_io(p / 0.35)
        z *= zz
        cx = SW / 2 + (sg["cx"] * SW - SW / 2) * ease_io(p / 0.35)
        cy = SH / 2 + (sg["cy"] * SH - SH / 2) * ease_io(p / 0.35)
    if sg["cut"]:
        z += 0.12 * math.exp(-(t - sg["a"]) / 0.12)
    sx = sy = 0
    for c in CARDS:
        dt = t - c["e"]
        if 0 <= dt < 0.35:
            k = (1 - dt / 0.35) * 9; sx += k * math.sin(dt * 90); sy += k * math.cos(dt * 77)
    for co in CALLOUTS:
        dt = t - co["s"]
        if 0 <= dt < 0.2: sx += (1 - dt / 0.2) * 4 * math.sin(dt * 120)
    sc = W / SW * z
    # keep the frame covered when zooming off-centre
    cx = clamp(cx, SW / 2 / z * (W / SW) / (W / SW), SW - SW / 2 / z)
    cy = clamp(cy, SH / 2 / z, SH - SH / 2 / z)
    M = np.array([[sc, 0, W / 2 - cx * sc + sx], [0, sc, H / 2 - cy * sc + sy]], np.float32)
    out = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    return grade(out)

# ---------------- countdown card ----------------
RAYS = {}
def rays(color):
    if color not in RAYS:
        S = 1900; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2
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
    d = ImageDraw.Draw(im)
    ang = 360 * ease_out(lt / 0.55); rr = 255 * ease_out_back(lt / 0.3, 1.2)
    if rr > 5:
        d.arc((cx - rr, cy - rr, cx + rr, cy + rr), -90, -90 + ang, fill=(255, 255, 255, 235), width=14)
        d.arc((cx - rr - 26, cy - rr - 26, cx + rr + 26, cy + rr + 26), 90, 90 + ang * 0.7, fill=hexc(col, 200), width=5)
    rng = np.random.default_rng(c["n"]); pt = lt - 0.08
    if pt > 0:
        for k in range(36):
            a = rng.uniform(0, 2 * math.pi); sp = rng.uniform(300, 900); sz = rng.uniform(5, 14)
            dist = sp * (1 - math.exp(-pt * 3.2)) * 0.9 + 90
            px, py = cx + dist * math.cos(a), cy + dist * math.sin(a); al = int(255 * clamp(1 - pt / 0.75))
            d.ellipse((px - sz, py - sz, px + sz, py + sz), fill=(255, 255, 255, al) if k % 3 == 0 else hexc(col, al))
    for k in range(5):
        pa = clamp((lt - 0.1 - k * 0.07) / 0.15)
        if pa > 0: paste_center(im, paw(46, (255, 255, 255, int(150 * pa))), 150 + k * 105, H * 0.93 + (12 if k % 2 else -12), rot=-15 if k % 2 else 15)
    s = 0.35 + 0.65 * elastic(lt / 0.5) if lt < 0.5 else 1 + 0.03 * (lt - 0.5)
    num = text_layer(str(c["n"]), FB, 360, stroke=10, grad=((255, 255, 255, 255), C))
    out_k = clamp((lt - (dur - 0.14)) / 0.14)
    paste_center(im, num, cx, cy, scale=s * (1 + 0.8 * out_k), alpha=1 - out_k)
    pl = text_layer("NUMMER", FB, 70, stroke=6)
    paste_center(im, pl, cx, cy - 330 + 40 * (1 - ease_out_back(lt / 0.3)), scale=ease_out_back(lt / 0.25), alpha=1 - out_k)
    pk = ease_out_back((lt - 0.12) / 0.3)
    if pk > 0:
        lab2 = text_layer(c["label"], FB, 44, fill=(15, 15, 20, 255), shadow=False)
        P = pill(lab2.width + 10, 92, (255, 255, 255, 255), outline=C, ow=6)
        P.alpha_composite(lab2, (int(P.width / 2 - lab2.width / 2), int(P.height / 2 - lab2.height / 2)))
        paste_center(im, P, cx, cy + 340 + 80 * (1 - pk), scale=min(0.6 + 0.4 * pk, (W - 40) / P.width), alpha=clamp(pk) * (1 - out_k))
    fl = max(clamp(1 - lt / 0.12), clamp((lt - (dur - 0.06)) / 0.06))
    if fl > 0: im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * fl * 0.9))))
    return im

# ---------------- captions ----------------
def build_groups():
    groups = []; cur = []
    for w in TL["words"]:
        txt = w["w"]
        if cur and (len(cur) >= 3 or sum(len(x["w"]) for x in cur) + len(txt) > 17 or w["seg"] != cur[-1]["seg"]):
            groups.append(cur); cur = []
        cur.append(w)
        if txt[-1] in ",.!?": groups.append(cur); cur = []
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
    else: return None, None
    lt = t - s
    act = max([k for k, w in enumerate(g) if w["s"] <= t] or [0])
    parts = []
    for k, w in enumerate(g):
        active = k == act
        col = (255, 225, 40, 255) if active else (255, 255, 255, 255)
        if w["kind"] == "n" and not active: col = (255, 70, 90, 255)
        parts.append(text_layer(w["w"].upper(), FB, 42 * (1.12 if active else 1.0), fill=col, stroke=5))
    gap = -24
    tw = sum(p.width for p in parts) + gap * (len(parts) - 1); th = max(p.height for p in parts)
    lay = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); x = 0
    for p in parts:
        lay.alpha_composite(p, (x, (th - p.height) // 2)); x += p.width + gap
    if lay.width > 470:
        k = 470 / lay.width; lay = lay.resize((int(lay.width * k), int(lay.height * k)), Image.BICUBIC)
    return lay, 0.7 + 0.3 * ease_out_back(lt / 0.16, 2.2)

# ---------------- HUD / overlays ----------------
STORY_RANGE = {}
for sg in SEGS:
    a, b = STORY_RANGE.get(sg["story"], (sg["a"], sg["b"]))
    STORY_RANGE[sg["story"]] = (min(a, sg["a"]), max(b, sg["b"]))

def hud(im, t, sg):
    n = sg["story"]
    if n == 0: return
    col = RANK[n]; a, b = STORY_RANGE[n]
    k = ease_out_back((t - a - 0.15) / 0.35)
    if k <= 0: return
    label = next(c["label"] for c in CARDS if c["n"] == n)
    badge = Image.new("RGBA", (120, 120), (0, 0, 0, 0)); d = ImageDraw.Draw(badge)
    d.ellipse((6, 6, 114, 114), fill=(255, 255, 255, 255)); d.ellipse((14, 14, 106, 106), fill=hexc(col))
    nl = text_layer(f"#{n}", FB, 46, stroke=3, shadow=False)
    badge.alpha_composite(nl, (60 - nl.width // 2, 60 - nl.height // 2))
    paste_center(im, badge, 80, 120, scale=k, rot=10 * (1 - k))
    lab = text_layer(label, FB, 32, shadow=False)
    P = pill(lab.width - 10, 64, (12, 12, 18, 200))
    P.alpha_composite(lab, (P.width // 2 - lab.width // 2, P.height // 2 - lab.height // 2 - 1))
    paste_center(im, P, 150 + P.width / 2 - 20 * (1 - clamp(k)), 120, alpha=clamp(k))
    for j, m in enumerate([3, 2, 1]):
        x = W - 46; y = 300 + j * 58; d2 = ImageDraw.Draw(im)
        if m == n:
            d2.ellipse((x - 24, y - 24, x + 24, y + 24), fill=hexc(RANK[m]), outline=(255, 255, 255, 255), width=4)
            tl = text_layer(str(m), FB, 28, shadow=False)
        else:
            done = m > n
            d2.ellipse((x - 17, y - 17, x + 17, y + 17), fill=(255, 255, 255, 150 if done else 70))
            tl = text_layer(str(m), FB, 20, fill=(20, 20, 20, 255) if done else (255, 255, 255, 200), shadow=False)
        paste_center(im, tl, x, y)
    p = clamp((t - a) / (b - a)); d3 = ImageDraw.Draw(im)
    d3.rounded_rectangle((30, H - 26, W - 30, H - 18), radius=4, fill=(255, 255, 255, 60))
    d3.rounded_rectangle((30, H - 26, 30 + (W - 60) * p, H - 18), radius=4, fill=hexc(col, 230))

def replay_overlay(im, t, sg):
    lt = t - sg["a"]
    d = ImageDraw.Draw(im)
    # cinematic bars + REPLAY tag
    bar = int(70 * ease_out(lt / 0.3))
    d.rectangle((0, 0, W, bar), fill=(0, 0, 0, 255)); d.rectangle((0, H - bar, W, H), fill=(0, 0, 0, 255))
    k = ease_out_back(lt / 0.3, 2)
    tag = text_layer("REPLAY", FB, 40, shadow=False)
    sp = text_layer(f"{(sg['s1'] - sg['s0']) / (sg['b'] - sg['a']):.1f}x".replace(".", ","), FB, 30, fill=(255, 225, 40, 255), shadow=False)
    P = pill(tag.width + sp.width + 30, 70, (12, 12, 18, 220), outline=(255, 255, 255, 255), ow=4)
    blink = 255 if int(lt * 2.5) % 2 == 0 else 60
    ImageDraw.Draw(P).ellipse((26, P.height / 2 - 10, 46, P.height / 2 + 10), fill=(255, 50, 60, blink))
    P.alpha_composite(tag, (44, P.height // 2 - tag.height // 2))
    P.alpha_composite(sp, (44 + tag.width - 18, P.height // 2 - sp.height // 2))
    paste_center(im, P, W / 2, 235, scale=k)

def callouts(im, t):
    for i, co in enumerate(CALLOUTS):
        e = co["e"]
        for c in CARDS:
            if co["s"] < c["s"] < e: e = c["s"] - 0.15
        if not (co["s"] <= t < e): continue
        lt = t - co["s"]; dur = e - co["s"]
        k = ease_out_back(lt / 0.22, 2.5); out = clamp((lt - (dur - 0.15)) / 0.15)
        dark = co["color"] in ("ffc800", "ffffff")
        txt = text_layer(co["text"], FB, 58, fill=(20, 20, 20, 255) if dark else (255, 255, 255, 255), shadow=False)
        P = pill(txt.width + 20, 100, hexc(co["color"]), outline=(255, 255, 255, 255), ow=7)
        P.alpha_composite(txt, (P.width // 2 - txt.width // 2, P.height // 2 - txt.height // 2))
        S = Image.new("RGBA", (P.width + 40, P.height + 40), (0, 0, 0, 0))
        sh = Image.new("RGBA", S.size, (0, 0, 0, 0)); sh.putalpha(0)
        a = Image.new("L", S.size, 0); a.paste(P.getchannel("A").point(lambda v: int(v * .5)), (20, 28))
        sh.putalpha(a); S = sh.filter(ImageFilter.GaussianBlur(8)); S.alpha_composite(P, (20, 20))
        rot = (-6 if i % 2 else 6) + 3 * math.sin(lt * 6); cy = 400 + 10 * math.sin(lt * 4)
        paste_center(im, S, W / 2, cy, scale=min(k * (1 - 0.5 * out), (W - 30) / S.width), alpha=1 - out, rot=rot)
        if lt < 0.4:
            d = ImageDraw.Draw(im); q = lt / 0.4
            for j in range(10):
                an = j * 2 * math.pi / 10 + 0.3; r1 = 120 + 260 * ease_out(q); r2 = r1 + 40 * (1 - q)
                d.line((W / 2 + r1 * math.cos(an), cy + r1 * .55 * math.sin(an), W / 2 + r2 * math.cos(an), cy + r2 * .55 * math.sin(an)),
                       fill=hexc(co["color"], int(255 * (1 - q))), width=7)

def intro(im, t):
    end = CARDS[0]["s"]
    if t >= end: return
    out = clamp((t - (end - 0.25)) / 0.25)
    lines = [("VERBLÜFFENDE", 64, (255, 255, 255, 255), 0.05), ("TIERMOMENTE", 84, None, 0.3), ("VOR DER KAMERA", 44, (255, 225, 40, 255), 0.6)]
    y = 330
    for txt, sz, col, t0 in lines:
        k = ease_out_back((t - t0) / 0.3, 2.2)
        L = text_layer(txt, FB, sz, stroke=8, grad=((255, 240, 120, 255), (255, 110, 30, 255))) if col is None else text_layer(txt, FB, sz, fill=col, stroke=7)
        if k > 0: paste_center(im, L, W / 2, y + 30 * (1 - clamp(k)), scale=min(k * (1 + 0.03 * t) * (1 + out * .6), (W - 30) / L.width), alpha=clamp(k) * (1 - out))
        y += sz + 40
    tag = text_layer("TOP 3", FB, 40, fill=(15, 15, 20, 255), shadow=False)
    P = pill(tag.width + 10, 70, (255, 225, 40, 255))
    P.alpha_composite(tag, (P.width // 2 - tag.width // 2, P.height // 2 - tag.height // 2))
    paste_center(im, P, W / 2, 200, scale=ease_out_back(t / 0.3) * (1 - out), rot=-4)
    for j, (px, py, rot) in enumerate([(110, 270, -20), (610, 620, 25), (120, 700, 15), (600, 260, -10)]):
        k = ease_out_back((t - 0.2 - j * 0.15) / 0.3)
        if k > 0: paste_center(im, paw(64, (255, 255, 255, 200)), px, py, scale=k * (1 - out), rot=rot + 8 * math.sin(t * 5 + j))

LAST = None
def outro_frame(t):
    global LAST
    if LAST is None:
        f = cv2.resize(src_at(60.6, False), (W, H)); f = cv2.GaussianBlur(f, (0, 0), 18)
        LAST = (f * 0.45).astype(np.uint8)
    lt = t - OUTRO
    im = Image.fromarray(LAST).convert("RGBA")
    k1 = ease_out_back(lt / 0.35, 2); k2 = ease_out_back((lt - 0.25) / 0.35, 2); k3 = ease_out_back((lt - 0.55) / 0.35, 2)
    paste_center(im, text_layer("WELCHER MOMENT", FB, 62, stroke=7), W / 2, 470, scale=k1)
    paste_center(im, text_layer("WAR DEIN FAVORIT?", FB, 62, stroke=7, grad=((255, 240, 120, 255), (255, 110, 30, 255))), W / 2, 550, scale=k2)
    paste_center(im, text_layer("Schreib's in die Kommentare!", FX, 40, stroke=4), W / 2, 650, scale=k3)
    if lt > 0.7:
        d = ImageDraw.Draw(im); yb = 760 + 18 * abs(math.sin((lt - 0.7) * 6))
        d.polygon([(W / 2 - 40, yb), (W / 2 + 40, yb), (W / 2, yb + 50)], fill=(255, 225, 40, 255))
        d.rectangle((W / 2 - 14, yb - 50, W / 2 + 14, yb), fill=(255, 225, 40, 255))
    k4 = ease_out_back((lt - 0.9) / 0.35, 2)
    if k4 > 0:
        fl = text_layer("FOLGEN FÜR MEHR", FB, 42, shadow=False)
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
    if t >= OUTRO: return outro_frame(t)
    card = next((c for c in CARDS if c["s"] <= t < c["e"]), None)
    if card:
        im = card_frame(card, t)
    else:
        sg = seg_at(t) or SEGS[-1]
        im = Image.fromarray(video_frame(t, sg)).convert("RGBA")
        if sg.get("replay"): replay_overlay(im, t, sg)
        hud(im, t, sg); intro(im, t); callouts(im, t)
        for c in CARDS:
            dt = t - c["e"]
            if 0 <= dt < 0.1: im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(200 * (1 - dt / 0.1)))))
        if sg["story"] == 0 and sg["cut"] and sg["a"] > 0 and t - sg["a"] < 0.08:  # flash cuts in the teaser
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(170 * (1 - (t - sg["a"]) / 0.08)))))
    cap_l, sc = caption_layer(t)
    if cap_l is not None:  # small captions, right side, between centre and bottom
        in_card = card is not None
        paste_center(im, cap_l, W - 22 - cap_l.width * sc / 2, 1050 if in_card else 950, scale=sc)
    return im

if ONLY:
    os.makedirs(f"{D}/prev", exist_ok=True)
    for s in ONLY: render(int(round(s * FPS))).convert("RGB").save(f"{D}/prev/p_{s:05.2f}.png")
    sys.exit()

ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                       "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", f"{D}/video2_noaudio.mp4"],
                      stdin=subprocess.PIPE)
for fi in range(NF):
    ff.stdin.write(render(fi).convert("RGB").tobytes())
    if fi % 300 == 0: print(fi, "/", NF, flush=True)
ff.stdin.close(); ff.wait()
print("ok")
