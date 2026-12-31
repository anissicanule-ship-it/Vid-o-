"""Video 36: the voice is the user's full mp3; the avatar parts are laid on it in sync (part 2 starts 29.0 s into the
mp3, measured by matching the two sound tracks), with unsynced avatar footage where the avatar runs out. Sections are reordered so the elephant story plays right
after the intro, but the spoken numbers keep their order (Number 8 first, then Number 7).
Hook = first 3.03 s of the sequence video, its narration removed with Demucs. Usage: build.py workdir"""
import sys, json, subprocess, numpy as np
from faster_whisper import WhisperModel
WD = sys.argv[1]
U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
A0, A1 = f"{U}/059d552f-VisionStory_-_AI_Video_Generator__AI_Character.mp4", f"{U}/51662a9d-VisionStory_-_AI_Video_Generator__AI_Character_1.mp4"
MP3, SEQ = f"{U}/62aac711-kikivoice-vc-file-2026-12-31-07-23-30-1196.mp3", f"{U}/de250641-1000096844.mp4"
def ff(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", MP3], capture_output=True, text=True).stdout)
# avatar on the mp3 timeline: part 1 0-29.0, part 2 from 29.0 (the mp3 is exactly their sound), then unsynced footage
v = "scale=720:1280,setsar=1,fps=25"
tail = dur - (29.0 + 29.08) + 0.2
ff("-i", A0, "-i", A1, "-filter_complex",
   f"[0:v]{v},trim=0:29,setpts=PTS-STARTPTS[a];[1:v]{v},setpts=PTS-STARTPTS[b];"
   f"[0:v]{v},trim=5:{5 + tail:.2f},setpts=PTS-STARTPTS[c];[a][b][c]concat=n=3:v=1:a=0[v]",
   "-map", "[v]", "-c:v", "libx264", "-crf", "14", "-preset", "fast", f"{WD}/av_line.mp4")
m = WhisperModel("small", compute_type="int8")
a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", MP3, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
ws = [w for s in m.transcribe(a, language="en", word_timestamps=True)[0] for w in s.words]
n = [(w.start, ws[i + 1].end) for i, w in enumerate(ws[:-1]) if "umber" in w.word]
(n8a, n8b), (n7a, n7b) = n[0], n[1]
pre8 = n8a - 0.05; pre7 = n7a - 0.05
# pieces on the mp3 timeline: intro | "Number 8" | elephant story | "Number 7" | crocodile story
P = [(0, pre8), (pre8, n8b + 0.15), (n7b + 0.15, dur), (pre7, n7b + 0.15), (n8b + 0.15, pre7)]
fc = "".join(f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS[v{i}];[1:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo[a{i}];" for i, (s, e) in enumerate(P))
fc += "".join(f"[v{i}][a{i}]" for i in range(len(P))) + f"concat=n={len(P)}:v=1:a=1[v][au]"
ff("-i", f"{WD}/av_line.mp4", "-i", MP3, "-filter_complex", fc, "-map", "[v]", "-map", "[au]", "-map_metadata", "-1",
   "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-c:a", "aac", "-b:a", "256k", f"{WD}/woman_full.mp4")
L = [e - s for s, e in P]; t = np.cumsum([0] + L)
cuts = dict(card8=t[1], eleph=t[2], card7=t[3], croc=t[4], total=t[5])
json.dump(cuts, open(f"{WD}/cuts.json", "w")); print(cuts)
# hook: first 3.03 s of the sequence, narration removed
ff("-ss", "0", "-t", "3.10", "-i", SEQ, "-an", "-c:v", "libx264", "-crf", "14", f"{WD}/hook_v.mp4")
subprocess.run([sys.executable, "/home/user/Vid-o-/tools/video21/novoice.py", f"{WD}/../dmx", SEQ, "0", "3.10", f"{WD}/hook_a.wav"], check=True)
ff("-i", f"{WD}/hook_v.mp4", "-i", f"{WD}/hook_a.wav", "-c:v", "copy", "-c:a", "aac", "-shortest", f"{WD}/hook.mp4")
# captions
a = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f"{WD}/woman_full.mp4", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
out = [dict(start=s.start, end=s.end, text=s.text, words=[[round(w.start, 2), round(w.end, 2), w.word] for w in s.words])
       for s in m.transcribe(a, language="en", word_timestamps=True)[0]]
json.dump(out, open(f"{WD}/w.json", "w"))
print(" ".join(w[2] for s in out for w in s["words"])[:400])
