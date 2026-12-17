"""Original score for Invitation to the Star Sea. All sound generated at 48 kHz."""

import numpy as np
import scipy.signal as sg
from pathlib import Path
import subprocess

R = 48000
duration = 17.5
music = np.zeros((round(R * duration), 2))
rng = np.random.default_rng(918)


def mix(at, v, pan=0):
    a = round(at * R)
    w = min(len(v), len(music) - a)
    if w <= 0:
        return
    music[a : a + w, 0] += v[:w] * np.sqrt(0.5 - pan * 0.47)
    music[a : a + w, 1] += v[:w] * np.sqrt(0.5 + pan * 0.47)


def time(d):
    return np.arange(int(d * R)) / R


def note(at, n, level, decay=1.0, pan=0, k="glass"):
    hz = 440 * 2 ** ((n - 69) / 12)
    t = time(decay * (1.7 if k == "strings" else 3))
    phase = t * hz * 2 * np.pi
    if k == "strings":
        env = (1 - np.exp(-t * 8)) ** 2 * np.minimum(
            1, np.maximum(0, (1.7 * decay - t) / (0.7 * decay))
        ) ** 1.6
        for i in (-1, 1):
            a = phase * (1 + i * 0.0028) + 0.182 * np.sin(29 * t + 0.2 * n + i)
            w = (
                np.sin(a)
                + 0.41 * np.sin(a * 2)
                + 0.19 * np.sin(a * 3)
                + 0.124 * np.sin(4 * a)
                + 0.054 * np.sin(7 * a)
            )
            mix(at, w * env * level * 0.36, pan * 0.3 + i * 0.67)
        return
    if k == "glass":
        osc = (
            np.sin(phase)
            + 0.31 * np.sin(phase * 2.002) * np.exp(-t * 2.1)
            + 0.16 * np.sin(phase * 3.994) * np.exp(-t * 6)
            + 0.1 * np.sin(phase * 5.393) * np.exp(-t * 12)
        )
        env = (1 - np.exp(-280 * t)) * np.exp(-t * 3.1 / decay)
    else:
        osc = (
            np.sin(phase + 0.31 * np.sin(phase * 1.001) * np.exp(-9 * t))
            + 0.42 * np.sin(phase * 2.003) * np.exp(-t * 4)
            + 0.28 * np.sin(phase * 3.01) * np.exp(-t * 7)
            + 0.079 * np.sin(phase * 6.023) * np.exp(-t * 4)
        )
        env = (1 - np.exp(-420 * t)) * np.exp(-t * 2.55 / decay)
    mix(at, osc * env * level, pan)


def wind(at, d, level, freq=1200, pan=0, rev=False):
    t = time(d)
    n = sg.sosfilt(
        sg.butter(2, [freq * 0.35, freq * 1.45], btype="bandpass", fs=R, output="sos"),
        rng.normal(size=len(t)),
    )
    v = (1 - np.exp(-t * 29 / d)) * np.exp(-t * 6 / d) * n
    mix(at, (v[::-1] if rev else v) * level / (v.std() * 5.5), pan)


def drum(at, g):
    t = time(2.2)
    v = (
        np.sin(2 * np.pi * (t * 47 + 2.78 * (1 - np.exp(-t * 26))))
        + np.sin(2 * np.pi * t * 86) * 0.32
    )
    mix(at, v * g * (1 - np.exp(-t * 190)) * np.exp(-4.75 * t))
    wind(at, 1.13, g * 0.36, 188)
    wind(at, 0.3, g * 0.157, 3720)


def rush(at, d, g):
    wind(at - d, d, g * 0.64, 476, -0.57, True)
    wind(at - d * 0.87, d * 0.87, g * 0.42, 1012, 0.53, True)
    wind(at, 1.2 * d, g * 0.64, 237, 0.7)
    wind(at, d * 0.93, 0.34 * g, 3080, -0.53)
    t = time(2 * d)
    mix(
        at - d,
        np.sin(np.pi * 2 * (477 * t - 91 * t * t / d))
        * np.exp(-(((t - d) / (0.32 * d)) ** 2))
        * g
        * 0.1,
    )


for j, chord in enumerate(
    [
        [47, 54, 62, 66, 69],
        [43, 50, 59, 62, 69],
        [38, 50, 57, 61, 66],
        [45, 52, 57, 62, 64],
        [40, 47, 55, 59, 66],
        [38, 45, 54, 61, 66],
        [38, 50, 57, 62, 66],
    ]
):
    at = 2.5 * j
    for i, n in enumerate(chord):
        note(
            at + 0.041 * i,
            n,
            0.159 if i == 0 else 0.099,
            2.14 if j != 6 else 1.43,
            k="strings",
        )
        if j != 6:
            note(at + i * 0.078, n + 12, 0.087, 1.61, (i - 2) / 4, "harp")
    if j in (1, 2, 4, 5):
        drum(at, 0.46 if j != 5 else 0.74)
    if j in (1, 3, 4):
        drum(at + 1.568, 0.22)
        drum(at + 1.876, 0.31)
for at, n in [
    (0, 81),
    (0.625, 78),
    (0.935, 81),
    (1.25, 86),
    (1.875, 88),
    (2.5, 90),
    (2.8125, 86),
    (3.125, 83),
    (3.75, 81),
    (4.375, 76),
    (5, 78),
    (5.625, 81),
    (6.25, 83),
    (6.5625, 81),
    (6.875, 78),
    (7.5, 76),
    (8.125, 81),
    (8.75, 85),
    (9.375, 83),
    (10, 79),
    (10.31, 76),
    (10.625, 74),
    (11.25, 81),
    (11.562, 86),
    (11.876, 88),
    (12.5, 90),
    (13.75, 81),
    (14.375, 86),
    (15, 88),
    (15.3125, 85),
    (15.625, 86),
]:
    note(at, n, 0.108, 1.45, 0.28 * np.sin(at))
    note(at, n - 12, 0.071, 0.84, -0.34, "harp")
for a in [1.07, 3.15, 4.28, 7.29, 9.59, 11.66, 12.31, 14.62]:
    for i, n in enumerate([62, 66, 69, 71, 74, 78, 81, 86, 88, 90, 93]):
        note(a + i * 0.046, n, 0.056, 0.78, 0.93 * (i / 5 - 1), "harp")
for a, d, g in [
    (2.44, 1.12, 0.42),
    (3.74, 0.48, 0.29),
    (4.99, 1.05, 0.57),
    (6.94, 0.41, 0.19),
    (7.82, 0.32, 0.32),
    (9.26, 0.49, 0.33),
    (10.39, 0.83, 0.47),
    (11.12, 0.47, 0.22),
    (12.24, 1.13, 0.64),
    (12.68, 0.56, 0.32),
]:
    rush(a, d, g)
for i in range(16):
    wind(7.53 + i * 0.022, 0.058, 0.098, 2300 + i * 190, (i - 8) / 10)
for a in [0.0, 2.37, 3.732, 5.0, 7.81, 9.96, 10.81, 12.39, 13.09]:
    for j, n in enumerate([93, 98, 102, 105, 110, 114]):
        note(a + 0.024 * j, n, 0.053, 1.3, rng.uniform(-1, 1))
for j, n in enumerate([81, 86, 90, 93, 98]):
    a = 13.13 + j * 0.178
    note(a, n, 0.22, 1.15, (j - 2) * 0.23)
    note(a, n - 12, 0.13, 1.47)
    wind(a, 0.25, 0.063, 5800)
for i in range(16):
    wind(0.2 + i * 0.989, 1.64, 0.028, 5500, rng.uniform(-1, 1))
# Stereo tail, early room reflections and headroom
for ch in [0, 1]:
    t = time(2.51)
    ir = rng.normal(size=len(t)) * np.exp(-t * 3.18) * (1 - np.exp(-t * 54))
    ir = sg.sosfilt(sg.butter(1, 7700, fs=R, output="sos"), ir)
    ir *= 0.46 / np.linalg.norm(ir)
    for ix, g in [(0.055, 0.16), (0.215, 0.085), (0.31, 0.105)]:
        ir[int(ix * R)] += g
    music[:, ch] += sg.fftconvolve(music[:, ch], ir)[: len(music)]
music = np.tanh(music * 1.33)
music *= 0.937 / max(abs(music).max(), 0.001)
music[-R:] *= np.linspace(1, 0, R)[:, None] ** 1.67
music[:1500] *= np.linspace(0, 1, 1500)[:, None]
print("stereo peak, RMS", abs(music).max(), np.sqrt(np.mean(music**2)))
subprocess.run(
    [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "f32le",
        "-ar",
        str(R),
        "-ac",
        "2",
        "-i",
        "-",
        "-c:a",
        "libmp3lame",
        "-b:a",
        "256k",
        str(Path(__file__).resolve().parent / "assets/score.mp3"),
    ],
    input=music.astype("<f4").tobytes(),
    check=True,
)
