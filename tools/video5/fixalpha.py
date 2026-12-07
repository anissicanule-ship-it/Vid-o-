"""Clean the RVM matte: drop the chair back behind her right shoulder and soften the frame's right edge."""
import sys, subprocess, numpy as np
src, vid, out = sys.argv[1], sys.argv[2], sys.argv[3]
W, H = 480, 852
x = np.arange(W)[None, :]; y = np.arange(H)[:, None]
keep = np.ones((H, W), np.float32)
chair = ((y < 485) & (x > 419)) | ((y < 410) & (x > 401))                          # chair back: dark pixels right of her hair
keep *= np.clip((476 - x) / 20, 0, 1)                  # soft right edge
rd = subprocess.Popen(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
rv = subprocess.Popen(["ffmpeg", "-v", "error", "-i", vid, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", "30",
                       "-i", "-", "-c:v", "ffv1", out], stdin=subprocess.PIPE)
while True:
    b = rd.stdout.read(W * H)
    if len(b) < W * H: break
    a = np.frombuffer(b, np.uint8).reshape(H, W).astype(np.float32)
    l = np.frombuffer(rv.stdout.read(W * H), np.uint8).reshape(H, W)
    k = keep * np.where(chair & (l < 90), 0, 1)
    wr.stdin.write((a * k).astype(np.uint8).tobytes())
wr.stdin.close(); wr.wait()
