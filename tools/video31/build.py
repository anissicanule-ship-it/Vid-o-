"""Video 31 (English): the avatar's sections are put in a new order (middle clip first, first clip last) and the
spoken numbers (separate voice file) are placed before each section, counting down 7 to 1.
Usage: build.py workdir  -> workdir/woman_full.mp4, workdir/plan.json"""
import sys, json, subprocess
U = "/root/.claude/uploads/4dad0c5f-4db0-57d9-911f-a83c120d79e9"
WD = sys.argv[1]
A0 = f"{U}/99600a45-VisionStory_-_AI_Video_Generator__AI_Character.mp4"     # avatar time 0-29.00
A1 = f"{U}/15aab3ac-VisionStory_-_AI_Video_Generator__AI_Character_3.mp4"   # avatar time 29.00-54.92
NUMS = f"{U}/a0b9e476-kikivoice-cloned-file-2026-12-28-13-54-32-2624.mp3"
NUM = {1: (0.00, 0.80), 2: (1.20, 1.85), 3: (2.30, 2.95), 4: (3.35, 4.25), 5: (4.55, 5.35), 6: (5.70, 6.50), 7: (6.80, 7.60)}
# (name, avatar start, avatar end, clip start, clip end)  avatar time
SECT = {"pit": (3.25, 11.20, 3.00, 10.90), "tunnel": (11.45, 20.25, 11.00, 19.97), "flood": (20.30, 26.45, 20.10, 26.53),
        "hotel": (26.55, 32.95, 26.60, 32.50), "dinner": (33.00, 39.10, 32.60, 38.77), "science": (39.15, 45.35, 38.90, 45.27),
        "tree": (45.45, 52.25, 45.40, 52.70)}
ORDER = ["hotel", "tunnel", "science", "flood", "tree", "dinner", "pit"]   # middle first, first last
INTRO, PAUSE, OUTRO = (0.00, 3.15), 1.60, (52.30, 54.92)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", A0, "-i", A1, "-filter_complex",
                "[0:v]scale=720:1280,setsar=1,fps=25[a];[1:v]scale=720:1280,setsar=1,fps=25[b];"
                "[0:a]aresample=48000,aformat=channel_layouts=stereo[x];[1:a]aresample=48000,aformat=channel_layouts=stereo[y];"
                "[a][x][b][y]concat=n=2:v=1:a=1[v][au]", "-map", "[v]", "-map", "[au]", "-c:v", "libx264", "-crf", "12",
                "-preset", "fast", "-c:a", "pcm_s16le", f"{WD}/avatar_cont.mkv"], check=True)
P, plan, t = [], [], 0.0   # pieces: (kind, a, d) kind av = avatar video+audio, frz = frozen frame + silence, num = number audio
def add(kind, a, d):
    global t; P.append((kind, a, d)); t += d
add("av", INTRO[0], INTRO[1] - INTRO[0]); add("frz", INTRO[1], PAUSE)
plan.append(("hook", 0.0, t))
for k, name in enumerate(ORDER):
    n = 7 - k; a, b = NUM[n]; s0 = t; add("num", a, b - a + 0.15); plan.append(("card", s0, t, n))
    s0 = t; aa, ab, ca, cb = SECT[name]; add("av", aa, ab - aa); plan.append((name, s0, t, ca, cb))
add("av", OUTRO[0], OUTRO[1] - OUTRO[0]); plan[-1] = plan[-1][:2] + (t,) + plan[-1][3:]
fc = []
for i, (kind, a, d) in enumerate(P):
    if kind == "av":
        fc.append(f"[0:v]trim={a}:{a + d},setpts=PTS-STARTPTS[w{i}];[0:a]atrim={a}:{a + d},asetpts=PTS-STARTPTS[s{i}];")
    elif kind == "frz":
        fc.append(f"[0:v]trim={a - 0.04}:{a},setpts=PTS-STARTPTS,tpad=stop_duration={d}:stop_mode=clone,trim=0:{d}[w{i}];"
                  f"anullsrc=r=48000:cl=stereo,atrim=0:{d}[s{i}];")
    else:
        fc.append(f"[0:v]trim=40:{40 + d},setpts=PTS-STARTPTS[w{i}];"   # hidden behind the card
                  f"[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim={a}:{a + d},asetpts=PTS-STARTPTS[s{i}];")
n = len(P)
fc = "".join(fc).replace("[0:v]", "[V]").replace("[0:a]", "[A]")
fc = (f"[0:v]split={sum(1 for p in P)}" + "".join(f"[v{i}]" for i in range(n)) + ";"
      f"[0:a]asplit={n}" + "".join(f"[x{i}]" for i in range(n)) + ";"
      f"[1:a]asplit={n}" + "".join(f"[y{i}]" for i in range(n)) + ";") + "".join(
    seg.replace("[V]", f"[v{i}]").replace("[A]", f"[x{i}]").replace("[1:a]", f"[y{i}]") for i, seg in
    enumerate(s + ";" for s in fc.rstrip(";").split(";[") if False)) if False else fc
# simple route: give every piece its own input copies
parts = []
for i, (kind, a, d) in enumerate(P):
    seg = [x for x in fc.split(";") if f"[w{i}]" in x or f"[s{i}]" in x]
    parts += [x.replace("[V]", f"[v{i}]").replace("[A]", f"[x{i}]").replace("[1:a]", f"[y{i}]") for x in seg]
head = (f"[0:v]split={n}" + "".join(f"[v{i}]" for i in range(n)) + ";[0:a]asplit={n}".format(n=n) + "".join(f"[x{i}]" for i in range(n)) +
        f";[1:a]asplit={n}" + "".join(f"[y{i}]" for i in range(n)) + ";")
tail = "".join(f"[w{i}][s{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[wv][wa]"
graph = head + ";".join(parts) + ";" + tail
# unused split outputs must be consumed
used_x = {i for i, p in enumerate(P) if p[0] == "av"}; used_y = {i for i, p in enumerate(P) if p[0] == "num"}
graph = graph.replace(";" + tail, "".join(f";[x{i}]anullsink" for i in range(n) if i not in used_x) +
                      "".join(f";[y{i}]anullsink" for i in range(n) if i not in used_y) + ";" + tail)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{WD}/avatar_cont.mkv", "-i", NUMS, "-filter_complex", graph,
                "-map", "[wv]", "-map", "[wa]", "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-c:a", "aac", "-b:a", "256k",
                f"{WD}/woman_full.mp4"], check=True)
json.dump({"total": t, "plan": plan}, open(f"{WD}/plan.json", "w"), indent=1)
print(round(t, 2)); [print(p) for p in plan]
