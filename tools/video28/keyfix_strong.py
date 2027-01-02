"""Green-screen clean-up for the narrator: combine the RVM matte with a chroma key, pull the edge in by a pixel,
and remove green spill from her edges. Writes a despilled copy (audio copied untouched) and the new matte."""
import sys, subprocess, numpy as np, cv2
vid, alpha, out_vid, out_alpha = sys.argv[1:5]
W, H = 480, 852
rv = subprocess.Popen(["ffmpeg", "-v", "error", "-i", vid, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
ra = subprocess.Popen(["ffmpeg", "-v", "error", "-i", alpha, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
wv = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                       "-i", vid, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-c:a", "copy", out_vid],
                      stdin=subprocess.PIPE)
wa = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                       "-c:v", "ffv1", out_alpha], stdin=subprocess.PIPE)
k = np.ones((3, 3), np.uint8)
while True:
    b = rv.stdout.read(W * H * 3); a = ra.stdout.read(W * H)
    if len(b) < W * H * 3 or len(a) < W * H: break
    f = np.frombuffer(b, np.uint8).reshape(H, W, 3).astype(np.float32)
    al = np.frombuffer(a, np.uint8).reshape(H, W).astype(np.float32)
    r, g, bl = f[..., 0], f[..., 1], f[..., 2]
    green = g - np.maximum(r, bl)                         # how much greener than the other channels
    key = np.clip(1 - (green - 12) / 30, 0, 1) * 255      # stricter: faint green also goes
    al = np.minimum(al, key)
    al = cv2.erode(al, k, iterations=2); al[al < 60] = 0    # pull the edge in by two pixels, drop faint leftovers
    al = cv2.GaussianBlur(al, (3, 3), 0)
    f[..., 1] = np.minimum(g, (r + bl) / 2 + 2)              # stronger despill on hair and edges
    wv.stdin.write(f.clip(0, 255).astype(np.uint8).tobytes())
    wa.stdin.write(al.clip(0, 255).astype(np.uint8).tobytes())
wv.stdin.close(); wa.stdin.close(); wv.wait(); wa.wait()
