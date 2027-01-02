"""Video 29 (English): narration = the complete voice file; the avatar video (driven by the same speech) is laid
on it in sync, its own voice removed with Demucs and only its background music kept, low. A pause is inserted
after the intro so the intro plays over the 5 s hook. Usage: build.py workdir"""
import sys, subprocess
U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
WD = sys.argv[1]
A0 = f"{U}/aa969773-VisionStory_-_AI_Video_Generator__AI_Character.mp4"    # voice time = avatar time + 0.05
A1 = f"{U}/311c5c74-VisionStory_-_AI_Video_Generator__AI_Character_1.mp4"  # voice time = avatar time + 29.07
CUT, PAUSE, VEND, AEND = 2.00, 3.00, 60.36, 58.15
run = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
# avatar on the voice clock: A0 from 0.05, a 0.07 s hold, then A1
run("-i", A0, "-i", A1, "-filter_complex",
    "[0:v]scale=720:1280,setsar=1,fps=25,tpad=start_duration=0.05:start_mode=clone:stop_duration=0.03:stop_mode=clone[a];"
    "[1:v]scale=720:1280,setsar=1,fps=25[b];[a][b]concat=n=2:v=1:a=0[v];"
    "[0:a]aresample=48000,aformat=channel_layouts=stereo,adelay=50|50,apad=pad_dur=0.03[x];"
    "[1:a]aresample=48000,aformat=channel_layouts=stereo[y];[x][y]concat=n=2:v=0:a=1[au]",
    "-map", "[v]", "-map", "[au]", "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-c:a", "pcm_s16le", f"{WD}/avatar_cont.mkv")
run("-i", f"{WD}/avatar_cont.mkv", "-vn", f"{WD}/avatar_cont.wav")
subprocess.run([sys.executable, "/home/user/Vid-o-/tools/video21/novoice.py", "/tmp/claude-0/s/998524001998/scratchpad/dmx",
                f"{WD}/avatar_cont.wav", "0", "60", f"{WD}/music.wav"], check=True)
# final clock: [0,CUT) as is, PAUSE inserted (avatar frozen, silence), then the rest; past AEND the avatar reuses earlier talking
F = 40.0
run("-i", f"{WD}/voice_full.wav", "-i", f"{WD}/avatar_cont.mkv", "-i", f"{WD}/music.wav", "-filter_complex",
    f"[0:a]atrim=0:{CUT},asetpts=PTS-STARTPTS[v0];anullsrc=r=48000:cl=stereo,atrim=0:{PAUSE}[v1];"
    f"[0:a]atrim={CUT}:{VEND},asetpts=PTS-STARTPTS[v2];[v0][v1][v2]concat=n=3:v=0:a=1[voice];"
    f"[2:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[m0][m1];"
    f"[m0]atrim=0:{CUT},asetpts=PTS-STARTPTS[n0];anullsrc=r=48000:cl=stereo,atrim=0:{PAUSE}[n1];"
    f"[m1]atrim={CUT}:{AEND},asetpts=PTS-STARTPTS[n2];[n0][n1][n2]concat=n=3:v=0:a=1,apad=whole_dur={VEND + PAUSE}[music];"
    f"[1:v]split=3[w0][w1][w2];[w0]trim=0:{CUT},setpts=PTS-STARTPTS,tpad=stop_duration={PAUSE}:stop_mode=clone[u0];"
    f"[w1]trim={CUT}:{AEND},setpts=PTS-STARTPTS[u1];[w2]trim={F}:{F + VEND - AEND},setpts=PTS-STARTPTS[u2];"
    "[u0][u1][u2]concat=n=3:v=1:a=0[wv]",
    "-map", "[wv]", "-map", "[voice]", "-map", "[music]", "-c:v", "libx264", "-crf", "12", "-preset", "fast",
    "-c:a", "pcm_s16le", f"{WD}/woman_full.mkv")
print("total", VEND + PAUSE)
