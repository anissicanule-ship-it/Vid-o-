"""Remove the black chair back above the narrator's shoulders from the matte (args: vid alpha out_alpha)."""
import sys, subprocess, numpy as np
vid, al, out = sys.argv[1:4]
W, H = 480, 852
y = np.arange(H)[:, None]; x = np.arange(W)[None, :]
inside = ((x - 240) / 260.0) ** 2 + ((y - 900) / 430.0) ** 2 <= 1  # rounded shoulders
inside |= (x > 170) & (x < 310)  # neck and chin
zone = (y >= 340) & (y < 700) & ~inside
rv = subprocess.Popen(["ffmpeg", "-v", "error", "-i", vid, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
ra = subprocess.Popen(["ffmpeg", "-v", "error", "-i", al, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", "30",
                       "-i", "-", "-c:v", "ffv1", out], stdin=subprocess.PIPE)
import cv2
while True:
    b = rv.stdout.read(W * H * 3); a = ra.stdout.read(W * H)
    if len(b) < W * H * 3 or len(a) < W * H: break
    f = np.frombuffer(b, np.uint8).reshape(H, W, 3); m = np.frombuffer(a, np.uint8).reshape(H, W).copy()
    dark = (f.max(2) < 70) & zone
    dark = cv2.dilate(dark.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    m[dark] = 0
    m = cv2.GaussianBlur(m, (3, 3), 0)
    wr.stdin.write(m.tobytes())
wr.stdin.close(); wr.wait()
