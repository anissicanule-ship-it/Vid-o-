"""Six 16:9 images of the video-25 edit shown as an editing timeline: preview of the frame under the playhead,
and tracks for captions, Nummer cards, clips (with thumbnails), the narrator, her voice, hook sound and boom.
Everything is drawn from the real edit (render25.py SEGS, w.json, video25.mp4). Generic look, no product branding, German labels.
Usage: timeline_images.py workdir outdir"""
import sys, json, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont
WD, OD = sys.argv[1], sys.argv[2]
src = open("/home/user/Vid-o-/tools/video25/render25.py").read()
src = src[:src.index("# ---------- base video")]
g = {}; sys.argv = ["x", WD, "/dev/null"]; exec(src, g)
SEGS, TOTAL = g["SEGS"], g["TOTAL"]
F = "/usr/share/fonts/opentype/inter/"
f12, f14, f16, f22 = (ImageFont.truetype(F + n, s) for n, s in (("Inter-Medium.otf", 13), ("Inter-SemiBold.otf", 15), ("Inter-SemiBold.otf", 17), ("Inter-Bold.otf", 24)))
W, H = 1920, 1080
BG, PANEL, TRACK, LINE = (24, 25, 28), (34, 36, 40), (44, 46, 52), (60, 63, 70)
def frame(path, t, w, h):
    b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf", f"scale={w}:{h}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return Image.frombuffer("RGB", (w, h), b)
VID, NAR = f"{WD}/video25.mp4", f"{WD}/woman.mkv"
a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", NAR, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
# timeline geometry
TX0, TX1, TY0 = 190, W - 30, 610
px = lambda t: TX0 + (TX1 - TX0) * t / TOTAL
ROWS = [("T1  Untertitel", 34), ("V3  Karten", 40), ("V2  Sprecherin", 56), ("V1  Clips", 78), ("A1  Stimme", 52), ("A2  Hook-Ton", 30), ("A3  Boom", 30)]
words = [w for s in json.load(open(f"{WD}/w.json")) for w in s["words"]]
groups = [words[i:i + 3] for i in range(0, len(words), 3)]
thumbs = {}
def clip_thumb(oa, ob):
    k = (oa, ob)
    if k not in thumbs: thumbs[k] = frame(VID, (oa + ob) / 2, 44, 78)
    return thumbs[k]
nar_thumb = [frame(NAR, t, 32, 56) for t in np.arange(1, TOTAL, 10)]
def draw(t, n):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 44), fill=PANEL); d.text((20, 12), "Projekt: video25_deutsch   |   1080 x 1920   30 B/s", font=f16, fill=(210, 212, 218))
    d.text((W - 300, 12), "Schnitt", font=f16, fill=(150, 154, 162))
    # media bin
    d.rectangle((12, 58, 560, 590), fill=PANEL); d.text((26, 68), "Medien", font=f16, fill=(220, 222, 228))
    items = ["hook_adler_hund.mp4", "sequenzen_zusammenschnitt.mp4", "sprecherin_teil_0390.mp4", "sprecherin_teil_0391.mp4", "sprecherin_teil_0396.mp4",
             "sprecherin_teil_0393.mp4", "sprecherin_teil_0395.mp4", "boom_effekt.wav", "untertitel_de.srt"]
    for i, it in enumerate(items):
        y = 104 + i * 50; d.rectangle((26, y, 546, y + 42), fill=TRACK); d.text((40, y + 12), it, font=f14, fill=(200, 203, 210))
    # preview
    d.rectangle((574, 58, 1346, 590), fill=(0, 0, 0))
    pv = frame(VID, t, 290, 516); im.paste(pv, (960 - 145, 66))
    tc = f"{int(t // 60):02d}:{int(t % 60):02d}:{int((t % 1) * 30):02d}"
    d.text((590, 560), tc, font=f22, fill=(240, 240, 240)); d.text((1240, 562), f"/ {int(TOTAL // 60):02d}:{int(TOTAL % 60):02d}", font=f16, fill=(160, 160, 160))
    # inspector
    d.rectangle((1360, 58, W - 12, 590), fill=PANEL); d.text((1376, 68), "Clip-Einstellungen", font=f16, fill=(220, 222, 228))
    cur = next((s for s in SEGS if s[3] <= t < s[4]), SEGS[-1])
    info = [("Quelle", "Hook" if cur[0] == 1 else "Zusammenschnitt"), ("Eingang", f"{cur[1]:.2f} s"), ("Karte", f"Nummer {cur[5]}" if cur[5] else "-"),
            ("Tempo", "Standbild" if cur[5] else f"{(cur[2] - cur[1]) / (cur[4] - cur[3]):.2f}x"), ("Spiegeln", "horizontal"),
            ("Farbe", "Sättigung 1,20, Kontrast 1,06"), ("Schärfe", "0,8"), ("Sprecherin", "freigestellt, unten links"), ("Untertitel", "Inter Black, gelb")]
    for i, (k, v) in enumerate(info):
        y = 108 + i * 48; d.text((1376, y), k, font=f14, fill=(150, 154, 162)); d.text((1530, y), v, font=f14, fill=(225, 228, 235))
    # timeline
    d.rectangle((0, 600, W, H), fill=PANEL)
    for s in range(0, int(TOTAL) + 1, 10):
        x = px(s); d.line((x, TY0, x, TY0 + 12), fill=(140, 140, 150)); d.text((x + 3, TY0 - 2), f"{s // 60}:{s % 60:02d}", font=f12, fill=(150, 150, 160))
    y = TY0 + 22
    for name, h in ROWS:
        d.rectangle((0, y, TX0 - 8, y + h - 4), fill=TRACK); d.text((10, y + h / 2 - 9), name, font=f14, fill=(205, 208, 215))
        d.rectangle((TX0, y, TX1, y + h - 4), fill=(38, 40, 45))
        if name.startswith("T1"):
            for gr in groups:
                d.rectangle((px(gr[0][0]), y + 4, max(px(gr[-1][1]) - 1, px(gr[0][0]) + 2), y + h - 8), fill=(200, 160, 40))
        elif name.startswith("V3"):
            for (_, _, _, oa, ob, c) in SEGS:
                if c: d.rectangle((px(oa), y + 3, px(ob) + 2, y + h - 7), fill=(230, 190, 50)); d.text((px(oa) + 1, y + 10), c, font=f12, fill=(20, 20, 20))
        elif name.startswith("V2"):
            d.rectangle((px(0), y + 2, px(TOTAL), y + h - 6), fill=(70, 110, 160))
            for i, th in enumerate(nar_thumb):
                x = px(1 + i * 10)
                if x + 32 < TX1: im.paste(th, (int(x), y + 0))
        elif name.startswith("V1"):
            for (inp, a0, a1, oa, ob, c) in SEGS:
                if c: continue
                col = (120, 80, 160) if inp == 1 else (60, 130, 110)
                d.rectangle((px(oa), y + 2, px(ob) - 2, y + h - 6), fill=col)
                if px(ob) - px(oa) > 50: im.paste(clip_thumb(oa, ob), (int(px(oa)) + 3, y + 0))
        elif name.startswith("A1"):
            n_ = int(TX1 - TX0); env = np.abs(a[: len(a) // n_ * n_]).reshape(n_, -1).max(1)
            for i, v in enumerate(env):
                hh = min(v * 1.6, 1) * (h - 10) / 2; cy = y + h / 2 - 2
                d.line((TX0 + i, cy - hh, TX0 + i, cy + hh), fill=(80, 170, 120))
        elif name.startswith("A2"):
            d.rectangle((px(0), y + 2, px(SEGS[0][4]), y + h - 6), fill=(130, 100, 170))
        elif name.startswith("A3"):
            d.rectangle((px(0), y + 2, px(1.6), y + h - 6), fill=(190, 90, 70))
        y += h
    x = px(t); d.line((x, TY0 - 4, x, H - 8), fill=(235, 60, 60), width=2); d.polygon([(x - 7, TY0 - 6), (x + 7, TY0 - 6), (x, TY0 + 4)], fill=(235, 60, 60))
    im.save(f"{OD}/montage_video25_{n}.png")
for n, t in enumerate([2.0, 5.1, 14.0, 30.0, 45.0, 57.0, 85.0, 100.0, 120.0], 1): draw(t, n)
print("ok")
