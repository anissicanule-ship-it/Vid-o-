"""Clean the RVM matte: soften the frame's right edge and fade out the half-transparent lap."""
import sys, subprocess, numpy as np
src, vid, out = sys.argv[1], sys.argv[2], sys.argv[3]
W, H = 480, 852
x = np.arange(W)[None, :]; y = np.arange(H)[:, None]
keep = np.ones((H, W), np.float32)
chair = np.zeros((H, W), bool)                         # no chair in this shot
keep *= np.clip((476 - x) / 20, 0, 1)                  # soft right edge
keep *= np.clip((800 - y) / 120, 0, 1)                  # her lap is half-transparent in the matte: fade it out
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
