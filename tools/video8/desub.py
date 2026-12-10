"""Remove the burned-in English captions (white words with a dark outline, lower middle) by inpainting."""
import sys, subprocess, numpy as np, cv2
src, out = sys.argv[1], sys.argv[2]
W, H = 480, 852
Y0, Y1 = 560, 650
rd = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "30",
                       "-i", "-", "-c:v", "libx264", "-crf", "12", "-preset", "fast", out], stdin=subprocess.PIPE)
k3 = np.ones((3, 3), np.uint8)
while True:
    b = rd.stdout.read(W * H * 3)
    if len(b) < W * H * 3: break
    f = np.frombuffer(b, np.uint8).reshape(H, W, 3).copy()
    band = f[Y0:Y1]
    hsv = cv2.cvtColor(band, cv2.COLOR_BGR2HSV)
    white = (hsv[..., 2] > 205) & (hsv[..., 1] < 50)
    dark = cv2.dilate((hsv[..., 2] < 80).astype(np.uint8), k3, iterations=2) > 0
    text = (white & dark).astype(np.uint8)
    # keep only clusters that look like a line of letters: grow, then require enough letter pixels per blob
    grown = cv2.dilate(text, np.ones((5, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(grown)
    m = np.zeros_like(text)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if w > 25 and 10 < h < 60 and text[lab == i].sum() > 40: m[lab == i] = 1
    m = cv2.dilate(m & cv2.dilate(text, k3, iterations=3), k3, iterations=3)
    if m.any(): f[Y0:Y1] = cv2.inpaint(band, m * 255, 4, cv2.INPAINT_TELEA)
    wr.stdin.write(f.tobytes())
wr.stdin.close(); wr.wait()
