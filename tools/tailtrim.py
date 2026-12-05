"""Cut XTTS hallucinated tails: keep audio up to the last expected word (+120 ms)."""
import sys, re, subprocess, soundfile as sf, librosa, numpy as np
D = '/tmp/claude-0/s/998524001998/scratchpad'; sys.path.insert(0, D)
from script_de import SEGMENTS
from faster_whisper import WhisperModel
m = WhisperModel('small', device='cpu', compute_type='int8')
norm = lambda s: re.sub(r'[^a-zäöüß]', '', s.lower())
for i, (st, en, text, k) in enumerate(SEGMENTS):
    p = f'{D}/tts_xtts/seg{i:02d}.wav'
    y, sr = sf.read(p)
    y16 = librosa.resample(y, orig_sr=sr, target_sr=16000)
    ws = [w for s in m.transcribe(y16, language='de', word_timestamps=True, condition_on_previous_text=False)[0] for w in s.words]
    last = norm(text.split()[-1])[:4]
    idx = [j for j, w in enumerate(ws) if norm(w.word)[:4] == last]
    dur = len(y) / sr
    if not idx: print(i, 'last word not found'); continue
    lend = ws[idx[-1]].end
    hop = int(0.01 * sr)
    rms = librosa.feature.rms(y=y, frame_length=hop * 4, hop_length=hop)[0]
    db = 20 * np.log10(rms + 1e-6)
    f0 = int(max(0, lend - 0.12) / 0.01)
    cut = None
    for f in range(f0, len(db) - 8):
        if (db[f:f + 8] < -38).all():  # 80 ms of silence
            if (db[f + 8:] > -32).sum() * 0.01 > 0.12:  # sound comes back afterwards -> tail
                cut = f * 0.01 + 0.04
            break
    if cut:
        n = int(cut * sr); fade = int(0.02 * sr)
        y = y[:n].copy(); y[-fade:] *= np.linspace(1, 0, fade)
        sf.write(p, y, sr)
        print(i, f'cut {dur:.2f}->{cut:.2f} (last word ends {lend:.2f})')
