"""Remove the burned-in English captions (white words with a dark outline, lower middle) by inpainting."""
import sys, subprocess, numpy as np, cv2
src, out = sys.argv[1], sys.argv[2]
W, H = (int(v) for v in subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                                         "-of", "csv=p=0", src], capture_output=True, text=True).stdout.split(",")[:2])
SC = H / 852  # tuned on 480x852; sizes below scale with the frame
Y0, Y1 = round(574 * SC), round(634 * SC)  # the captions' line
X0, X1 = round(30 * SC), round(450 * SC)
rd = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "30",
                       "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "fast", out], stdin=subprocess.PIPE)
k = max(1, round(SC))
k3 = np.ones((2 * k + 1, 2 * k + 1), np.uint8)

def mask(band):
    hsv = cv2.cvtColor(band, cv2.COLOR_BGR2HSV)
    white = (hsv[..., 2] > 185) & (hsv[..., 1] < 75)
    dark = cv2.dilate((hsv[..., 2] < 95).astype(np.uint8), k3, iterations=2) > 0
    text = (white & dark).astype(np.uint8)
    # every outlined white stroke inside the captions' line counts; inpainting a false hit costs little
    text[:, :X0] = 0; text[:, X1:] = 0
    m = cv2.dilate(text, np.ones((round(7 * SC), round(7 * SC)), np.uint8)) & cv2.morphologyEx(text, cv2.MORPH_CLOSE, np.ones((round(5 * SC), round(25 * SC)), np.uint8))
    return cv2.dilate(m | text, k3, iterations=4)

# masks are OR-ed with the neighbouring frames so fading words are caught too
prev_m, cur, cur_m = None, None, None
def emit(f, m):
    band = f[Y0:Y1]
    if m.any(): f[Y0:Y1] = cv2.inpaint(band, m * 255, round(5 * SC), cv2.INPAINT_TELEA)
    wr.stdin.write(f.tobytes())
while True:
    b = rd.stdout.read(W * H * 3)
    nxt = np.frombuffer(b, np.uint8).reshape(H, W, 3).copy() if len(b) == W * H * 3 else None
    nxt_m = mask(nxt[Y0:Y1]) if nxt is not None else None
    if cur is not None:
        m = cur_m.copy()
        if prev_m is not None: m |= prev_m
        if nxt_m is not None: m |= nxt_m
        emit(cur, m)
    prev_m, cur, cur_m = cur_m, nxt, nxt_m
    if nxt is None: break
wr.stdin.close(); wr.wait()
