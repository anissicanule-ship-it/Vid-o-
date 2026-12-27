"""Video 27: rebuild the narration in a new clip order (strongest clip first) from the complete voice track,
and cut the avatar video in step with it (the avatar was driven by the same audio, so lips stay in sync).
Usage: reorder.py workdir   -> workdir/voice.wav, workdir/woman_full.mp4, workdir/plan.json"""
import sys, json, subprocess
U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
WD = sys.argv[1]
AV = [f"{U}/ae27aa26-VisionStory_-_AI_Video_Generator__AI_Character_6.mp4",   # voice 0.00-4.22
      f"{U}/dbae3308-VisionStory_-_AI_Video_Generator__AI_Character_1.mp4",   # voice 4.22-33.22
      f"{U}/b3e3d5e8-VisionStory_-_AI_Video_Generator__AI_Character.mp4"]     # voice 33.22-58.22
AV_END = 58.22
GAP = 0.7
# (name, voice start, voice end, source clip start, source clip end) in the new order
SECT = [("intro", 0.00, 4.15, None, None),
        ("elk", 46.40, 60.60, 42.00, 56.17),
        ("gorilla", 19.20, 30.95, 14.77, 26.83),
        ("lion", 32.40, 45.45, 27.77, 41.10),
        ("lemur", 7.00, 18.30, 1.70, 13.83),
        ("gorilla2", 61.50, 64.22, 57.07, 60.02)]
FILL = 20.0
# spoken "Number N" in the voice track, placed before the clip that now has that number
NUM = {5: (5.90, 6.70), 4: (18.25, 19.00), 3: (31.10, 32.10), 2: (45.55, 46.25), 1: (60.60, 61.40)}  # avatar footage reused where the avatar video has no matching speech

subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", AV[0], "-i", AV[1], "-i", AV[2], "-filter_complex",
                "[0:v]trim=0:4.22,setpts=PTS-STARTPTS,scale=720:1280,setsar=1,fps=25[a];"
                "[1:v]scale=720:1280,setsar=1,fps=25[b];[2:v]scale=720:1280,setsar=1,fps=25[c];[a][b][c]concat=n=3:v=1:a=0[v]",
                "-map", "[v]", "-c:v", "libx264", "-crf", "12", "-preset", "fast", f"{WD}/avatar_cont.mp4"], check=True)

vpieces, apieces, plan, t = [], [], [], 0.0
def piece(vs, d, silent=False):
    global t
    if not silent and vs < AV_END < vs + d:   # split where the avatar video runs out
        piece(vs, AV_END - vs); piece(AV_END, vs + d - AV_END); return
    vpieces.append((None if silent else vs, d))
    a = vs if vs is not None and vs + d <= AV_END else FILL + (vs % 7)
    apieces.append((a, d)); t += d
for k, (name, vs, ve, cs, ce) in enumerate(SECT):
    if k:  # card gap
        a, b = NUM[6 - k]; plan.append(("card", t, t + (b - a), 6 - k)); piece(a, b - a)
    s0 = t; piece(vs, ve - vs)
    if k == 0: piece(ve, 0.35, silent=True)
    plan.append((name, s0, t, cs, ce))
piece(64.22, 0.6, silent=True)
fc, ins = [], []
for i, (vs, d) in enumerate(vpieces):
    fc.append(f"[0:a]atrim={vs}:{vs + d},asetpts=PTS-STARTPTS[v{i}];" if vs is not None else
              f"anullsrc=r=48000:cl=stereo,atrim=0:{d}[v{i}];")
for i, (a, d) in enumerate(apieces):
    fc.append(f"[1:v]trim={a}:{a + d},setpts=PTS-STARTPTS[w{i}];")
n = len(vpieces)
fc.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1[va];")
fc.append("".join(f"[w{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[wv]")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{WD}/voice_full.wav", "-i", f"{WD}/avatar_cont.mp4",
                "-filter_complex", "".join(fc), "-map", "[wv]", "-map", "[va]", "-c:v", "libx264", "-crf", "12",
                "-preset", "fast", "-c:a", "aac", "-b:a", "256k", f"{WD}/woman_full.mp4"], check=True)
json.dump({"total": t, "plan": plan}, open(f"{WD}/plan.json", "w"), indent=1)
print(round(t, 2)); [print(p) for p in plan]
