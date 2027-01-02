import sys, subprocess, numpy as np, cv2
src, out, ss, t = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
W, H = 720, 1280; Y0, Y1 = 850, 965
rd = subprocess.Popen(["ffmpeg","-v","error","-ss",ss,"-t",t,"-i",src,"-f","rawvideo","-pix_fmt","bgr24","-"],stdout=subprocess.PIPE)
wr = subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r","30","-i","-","-c:v","libx264","-crf","14",out],stdin=subprocess.PIPE)
k = np.ones((3,3),np.uint8)
while True:
    b = rd.stdout.read(W*H*3)
    if len(b) < W*H*3: break
    f = np.frombuffer(b,np.uint8).reshape(H,W,3).copy()
    band = f[Y0:Y1]
    hsv = cv2.cvtColor(band, cv2.COLOR_BGR2HSV)
    white = (hsv[...,2] > 200) & (hsv[...,1] < 50)
    dark = cv2.dilate((hsv[...,2] < 70).astype(np.uint8), k, iterations=3) > 0
    m = (white & dark).astype(np.uint8)
    m = cv2.dilate(m, k, iterations=2)
    # keep only clusters next to other letters: drop isolated specks
    m = cv2.dilate(m, k, iterations=3)
    f[Y0:Y1] = cv2.inpaint(band, m*255, 4, cv2.INPAINT_TELEA)
    wr.stdin.write(f.tobytes())
wr.stdin.close(); wr.wait()
