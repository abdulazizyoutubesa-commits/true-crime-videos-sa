#!/usr/bin/env python3
"""Procedural 'mystery' music bed — dark minor pads, sparse piano notes, sub drone, soft wind.
Fully generated here, so there are no licensing or Content ID problems.

    python3 music.py OUT.wav SECONDS [SEED]
"""
import sys
import numpy as np
import soundfile as sf

SR = 24000
# a few dark minor progressions (root notes in Hz for each chord, 3 voices)
def hz(n):  # MIDI -> Hz
    return 440.0 * 2 ** ((n - 69) / 12)

PROGRESSIONS = [
    [[50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52]],   # Dm  Bb  Gm  A
    [[45, 48, 52], [41, 45, 48], [43, 47, 50], [40, 44, 47]],   # Am  F   G   E
    [[47, 50, 54], [43, 47, 50], [45, 48, 52], [42, 46, 49]],   # Bm  G   Am  F#
]
SCALES = [[62, 65, 67, 69, 72, 74, 77], [57, 60, 62, 64, 67, 69, 72], [59, 62, 64, 66, 69, 71, 74]]
CHORD_SEC = 8.0


def pad_note(f, n, rng):
    t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    for det in (-0.6, 0.0, 0.7):                      # three slightly detuned voices
        ff = f * 2 ** (det / 1200 * 10)
        for h, amp in ((1, 1.0), (2, 0.35), (3, 0.18), (4, 0.08)):
            out += (amp * np.sin(2 * np.pi * ff * h * t + rng.uniform(0, 6.28))).astype(np.float32)
    return out / 4.0


def pluck(f, n):
    t = np.arange(n) / SR
    env = np.exp(-t * 1.4) * np.minimum(1, t / 0.01)
    s = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(4 * np.pi * f * t) + 0.15 * np.sin(6 * np.pi * f * t)) * env
    return s.astype(np.float32)


def make(seconds, seed=0):
    rng = np.random.default_rng(seed)
    prog = PROGRESSIONS[seed % len(PROGRESSIONS)]
    scale = SCALES[seed % len(SCALES)]
    total = int(seconds * SR) + SR
    out = np.zeros(total, np.float32)
    cn = int(CHORD_SEC * SR)
    fade = int(2.5 * SR)
    env = np.ones(cn + fade, np.float32)
    env[:fade] = np.linspace(0, 1, fade)
    env[-fade:] = np.linspace(1, 0, fade)
    i = 0
    pos = 0
    while pos < total:
        chord = prog[i % len(prog)]
        seg = sum(pad_note(hz(m), cn + fade, rng) for m in chord) * env * 0.22
        end = min(total, pos + len(seg))
        out[pos:end] += seg[:end - pos]
        # sparse, slow piano-like notes
        for k in range(2):
            if rng.random() < 0.7:
                p = pos + int(rng.uniform(0.5, CHORD_SEC - 1) * SR)
                note = pluck(hz(rng.choice(scale)), int(4 * SR)) * rng.uniform(0.10, 0.18)
                e = min(total, p + len(note))
                if p < total:
                    out[p:e] += note[:e - p]
        pos += cn
        i += 1
    t = np.arange(total) / SR
    out += (0.10 * np.sin(2 * np.pi * hz(prog[0][0] - 24) * t) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.05 * t))).astype(np.float32)
    # soft wind: filtered noise with slow swells
    noise = rng.standard_normal(total).astype(np.float32)
    k = np.ones(60, np.float32) / 60
    wind = np.convolve(noise, k, mode="same") * (0.04 + 0.03 * np.sin(2 * np.pi * 0.03 * t)).astype(np.float32)
    out += wind
    out = out[: int(seconds * SR)]
    out /= max(1e-6, np.abs(out).max()) * 1.05
    return out


if __name__ == "__main__":
    path, secs = sys.argv[1], float(sys.argv[2])
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    sf.write(path, make(secs, seed), SR)
