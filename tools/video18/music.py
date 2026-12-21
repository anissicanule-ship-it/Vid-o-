"""Synthesize a light action-style background loop (drums + pulsing bass + stabs), 128 bpm, written as WAV."""
import sys, wave, numpy as np
out, dur = sys.argv[1], float(sys.argv[2])
SR, BPM = 48000, 128
n = int(SR * dur); t = np.arange(n) / SR
beat = 60 / BPM; s16 = beat / 4
y = np.zeros(n)
rng = np.random.default_rng(7)
def add(at, sig):
    i = int(at * SR); j = min(n, i + len(sig))
    if i < n: y[i:j] += sig[:j - i]
def env(L, d): x = np.arange(int(L * SR)) / SR; return np.exp(-x / d)
kick_t = np.arange(int(0.35 * SR)) / SR
kick = np.sin(2 * np.pi * (45 + 90 * np.exp(-kick_t / 0.03)) * kick_t) * np.exp(-kick_t / 0.12)
snare = rng.standard_normal(int(0.2 * SR)) * env(0.2, 0.05) * 0.5 + np.sin(2 * np.pi * 190 * np.arange(int(0.2 * SR)) / SR) * env(0.2, 0.04) * 0.4
hat = np.diff(rng.standard_normal(int(0.05 * SR) + 1)) * env(0.05, 0.008) * 0.25
roots = [40, 40, 43, 38]  # E2 E2 G2 D2 (MIDI), one bar each
k = 0; tt = 0.0
while tt < dur:
    bar = int(tt / (4 * beat)) % 4
    step = k % 16
    if step in (0, 6, 8, 11): add(tt, kick)
    if step in (4, 12): add(tt, snare)
    if step % 2 == 0: add(tt, hat)
    f = 440 * 2 ** ((roots[bar] - 69) / 12) * (2 if step in (3, 7, 14) else 1)
    L = int(s16 * 0.9 * SR); x = np.arange(L) / SR
    bass = np.sign(np.sin(2 * np.pi * f * x)) * 0.18 * np.exp(-x / 0.09)
    add(tt, bass)
    if step == 0:  # string-like stab chord on each bar
        L = int(beat * 1.5 * SR); x = np.arange(L) / SR
        ch = sum(np.sin(2 * np.pi * 440 * 2 ** ((roots[bar] + 24 + iv - 69) / 12) * x) for iv in (0, 3, 7)) * 0.07
        add(tt, ch * np.minimum(1, x / 0.02) * np.exp(-x / 0.5))
    k += 1; tt += s16
# soften the bass square wave and fade in/out
from numpy.fft import rfft, irfft
Y = rfft(y); fr = np.fft.rfftfreq(n, 1 / SR); Y[fr > 7000] *= 0.2; y = irfft(Y, n)
fade = np.minimum(1, np.minimum(t / 1.0, (dur - t) / 2.0))
y = y * fade; y = y / np.abs(y).max() * 0.6
with wave.open(out, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype(np.int16).tobytes())
