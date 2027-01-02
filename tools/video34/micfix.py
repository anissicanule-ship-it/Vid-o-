"""Put the microphone back into the avatar matte: inside the mic's box (bottom-left, the mic is on a fixed stand),
every dark pixel is made opaque, and below the shoulder line the whole box (mic, stand, shirt). Usage: micfix.py woman.mkv alpha.mkv out_alpha.mkv"""
import sys, subprocess, numpy as np, cv2
vid, alpha, out = sys.argv[1:4]
W, H = 480, 852
X0, X1, Y0 = 0, 240, 560
rv = subprocess.Popen(["ffmpeg", "-v", "error", "-i", vid, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
ra = subprocess.Popen(["ffmpeg", "-v", "error", "-i", alpha, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
wa = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                       "-c:v", "ffv1", out], stdin=subprocess.PIPE)
k = np.ones((5, 5), np.uint8)
while True:
    y = rv.stdout.read(W * H); a = ra.stdout.read(W * H)
    if len(y) < W * H or len(a) < W * H: break
    y = np.frombuffer(y, np.uint8).reshape(H, W); a = np.frombuffer(a, np.uint8).reshape(H, W).copy()
    box = y[Y0:, X0:X1]
    m = (box < 70).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)          # fill small highlights on the mic body
    m = cv2.GaussianBlur(m, (3, 3), 0)
    m[40:, :230] = 255                                   # below the shoulder line it is all mic, stand and shirt
    a[Y0:, X0:X1] = np.maximum(a[Y0:, X0:X1], m)
    wa.stdin.write(a.tobytes())
wa.stdin.close(); wa.wait()
