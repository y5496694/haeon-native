"""Original PCM loops for the Vento driveline and timed course cues."""

import array
import math
import random
import wave
from pathlib import Path

out = Path(__file__).resolve().parents[1] / "examples/Marea/assets"
out.mkdir(exist_ok=True, parents=True)
R = 44100
tau = math.tau
rng = random.Random(593)


def make(name, values):
    data = array.array("h", [round(31990 * max(-1, min(1, s))) for s in values])
    with wave.open(str(out / (name + ".wav")), "wb") as dst:
        dst.setparams((1, 2, R, 0, "NONE", "none"))
        dst.writeframes(data.tobytes())


def tone(t, notes):
    v = 0
    for start, hz, sweep, decay, g in notes:
        a = t - start
        if a > 0:
            v += math.sin(tau * a * (hz + sweep * a)) * g * min(1, a * 440) * math.exp(-decay * a)
    return v


def noise(n, s):
    y = 0
    for i in range(n):
        y += s * (rng.random() * 2 - 1 - y)
        yield y


def motor():
    # One whole second at 3000 RPM, harmonic combustion pulses and gearbox whine.
    harmonics = [
        (50, 0.2),
        (75, 0.09),
        (100, 0.36),
        (125, 0.05),
        (150, 0.26),
        (200, 0.56),
        (250, 0.18),
        (300, 0.14),
        (350, 0.16),
        (400, 0.23),
        (500, 0.17),
        (600, 0.17),
        (800, 0.095),
        (1000, 0.078),
        (1210, 0.024),
        (1600, 0.036),
        (2050, 0.027),
    ]
    phases = [rng.random() * tau for _ in harmonics]
    for i, air in enumerate(noise(R, 0.45)):
        t = tau * i / R
        a = t + 0.00034 * math.sin(8 * t) + 0.00012 * math.sin(13 * t)
        base = sum(g * math.sin(f * a + p) for (f, g), p in zip(harmonics, phases))
        yield math.tanh(base + air * (0.27 + 0.12 * math.cos(200 * t))) * 0.86


make("motor", motor())
make("air", (v * 2.85 for v in noise(R * 2, 0.046)))
make(
    "skid",
    (
        0.66 * v
        + 0.18 * math.sin(815 * t + 0.79 * math.sin(18 * t))
        + 0.14 * math.sin(1240 * t + 0.48 * math.cos(19 * t))
        for t, v in ((tau * i / R, v) for i, v in enumerate(noise(R, 0.72)))
    ),
)
for name, d, notes in [
    ("count", 2.5, [(i * 0.833, 635, 0, 14, 0.5) for i in range(3)]),
    ("go", 0.76, [(0, 1240, 0, 6, 0.43), (0.03, 1860, 0, 7, 0.17)]),
    ("chime", 1.2, [(0, 554, 0, 6, 0.36), (0.10, 830, 0, 6, 0.31), (0.2, 1108, 0, 6, 0.22)]),
    (
        "end",
        2.9,
        [(i * 0.118, hz, 0, 2, 0.31) for i, hz in enumerate([139, 208, 277, 415, 554, 830, 1108])],
    ),
    ("split", 0.33, [(0, 920, 0, 19, 0.39), (0.073, 1230, 0, 19, 0.34)]),
    ("thud", 0.64, [(0, 82, -115, 9, 0.9), (0.07, 125, -140, 15, 0.55)]),
    ("clutch", 0.28, [(0, 220, -570, 32, 0.54), (0.034, 96, -64, 32, 0.61)]),
]:
    make(
        name,
        (
            tone(i / R, notes) + (v * math.exp(-i / R * 17) if name in ("thud", "clutch") else 0)
            for i, v in enumerate(noise(int(R * d), 0.63))
        ),
    )
