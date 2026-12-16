"""Generate the original Vesper level and PCM soundtrack from a fixed seed."""

from pathlib import Path
import random
import math
import wave
import array
import json
import re
import sys
from math import cos, sin, pi
from collections import defaultdict

out = Path(sys.argv[1])
if out.exists() and any(out.iterdir()):
    raise SystemExit("Use an empty output directory")
(out / "assets").mkdir(parents=True, exist_ok=True)
rand = random.Random(7281)
u = rand.uniform
pick = rand.choice
materials = {}


def mat(name, color, style="pbr", **kw):
    materials[name] = dict(color="#" + color, style=style, **kw)


for i, c in enumerate(["827971", "999081", "787674", "8f8573", "b2a18c"]):
    mat("slab" + str(i), c, "stone", moss=0.09, scale=0.9)
for i, c in enumerate(["363e40", "474c4d", "555959", "41474a", "485257"]):
    mat("crag" + str(i), c, "stone", moss=0.46, scale=0.48)
mat("temple", "635d58", "stone", moss=0.18)
mat("marble", "c4ab87", "stone", moss=0.14)
mat("dark", "29343b", "stone", moss=0.15)
mat("bronze", "ac692e", metal=0.73, roughness=0.37)
mat("gold", "f3ab47", metal=0.58, roughness=0.26, glow=0.15)
mat("filament", "ffc050", glow=1.76, metal=0.16)
mat("sun", "ffdc74", glow=5.4)
mat("aqua", "13dedb", glow=1.16, metal=0.52, roughness=0.23)
mat("moss", "52602f", "stone", moss=0.8)
mat("ocean", "053340", "sea", amplitude=0.18, shallow="#148c8b")
mat("pine", "144938", "stone", scale=0.7)
mat("bark", "4e382a")
mat("g1", "809241", "leaf", wind=0.72)
mat("g2", "bcc36a", "leaf", wind=0.93)
mat("g3", "b04123", "leaf", wind=1.25)
mat("petal", "ff8040", glow=0.33)
mat("cloth", "a42e1c", roughness=0.98)
mat("bird", "202831")
entities = {}
groups = defaultdict(list)


def q(seq):
    return [round(x, 4) for x in seq]


def mesh(kind, size=(1, 1, 1), **opts):
    return dict(kind=kind, size=q(size), **opts)


def obj(kind, xyz, size, material, rot=(0, 0, 0), **opts):
    return dict(kind=kind, at=q(xyz), size=q(size), mat=material, rot=q(rot), **opts)


def batch(kind, xyz, size, material, rot=(0, 0, 0), zone="base", tip=1.0, sides=8, shadow=True, far=None):
    groups[(zone, kind, material, tip, sides, shadow, far)].append(q([*xyz, *rot, *size]))


def box(*args, **kw):
    batch("box", *args, **kw)


def col(*args, **kw):
    batch("column", *args, **kw)


def tuft(x, y, z, n, r, zone):
    for _ in range(n):
        t = u(0, pi * 2)
        a = u(0, r)
        px, pz = x + a * cos(t), z + a * sin(t)
        size = u(0.35, 1.0)
        batch(
            "grass",
            (px, y - 0.04, pz),
            (size, u(0.15, 0.68), size),
            pick(["g1", "g1", "g2", "g2", "g3"]),
            (0, u(-180, 180), 0),
            zone=zone,
            shadow=False,
            far=56,
        )
        if u(0, 1) < 0.24:
            box(
                (px, y + u(0.19, 0.39), pz),
                (0.075, 0.058, 0.083),
                "petal",
                (u(-30, 30), u(-180, 180), u(-30, 30)),
                zone=zone,
                shadow=False,
                far=38,
            )


def pad(x, z, w, length, h=0):
    entities["base_" + str(len(entities))] = obj(
        "box", (x, h - 0.65, z), (w, 1.05, length), "dark", body="static"
    )
    # Continuous walkable surface beneath the individual paving stones.
    entities["floor_" + str(len(entities))] = dict(
        kind="marker", body="static", at=[x, h - 0.18, z], hitbox=[w, 0.36, length]
    )
    box((x, h - 1.18, z), (w + 0.25, 0.27, length + 0.25), "temple")
    box((x, h - 1.47, z), (w - 0.42, 0.44, length - 0.42), "dark")
    rows = round(length / 1.54)
    cols = round(w / 1.38)
    for i in range(rows):
        for j in range(cols):
            px = x - w / 2 + (j + 0.5) * w / cols
            pz = z - length / 2 + (i + 0.5) * length / rows
            box(
                (px, h - 0.107 + u(-0.014, 0.014), pz),
                (w / cols - 0.024, 0.21, length / rows - 0.028),
                "slab" + str(rand.randrange(5)),
                (0, u(-0.36, 0.36), 0),
            )
    for sign in (-1, 1):
        box((x + sign * (w * 0.5 - 0.18), h - 0.06, z), (0.32, 0.195, length), "marble")
        box((x + sign * (w * 0.5 - 0.37), h + 0.022, z), (0.033, 0.036, length), "bronze")
    for i in range(rows):
        pz = z - length / 2 + (i + 0.5) * length / rows
        for sign in (-1, 1):
            box((x + sign * 0.42, h + 0.025, pz), (0.022, 0.018, length / rows - 0.08), "gold")
        if i % 2 == 0:
            box((x, h + 0.03, pz), (0.22, 0.026, 0.22), "bronze", (0, 45, 0))
            box((x, h + 0.05, pz), (0.11, 0.024, 0.11), "gold", (0, 45, 0))
        else:
            box((x, h + 0.025, pz), (0.038, 0.018, 0.48), "gold")
    for z1 in [z - length * 0.32, z + length * 0.32]:
        col((x, -4, z1), (w * 0.86, 6.2, w * 0.75), "crag2", tip=1.12, sides=9)


pad(0, 21, 14, 10)
for i in range(10):
    z = 16.3 + 0.53 * i
    y = 0.146 * (i + 1)
    for j in range(-4, 5):
        box((1.35 * j, y - 0.106, z), (1.33, 0.21, 0.535), "slab" + str(rand.randrange(5)))
    box((0, y - 0.046, z - 0.27), (12.18, 0.036, 0.035), "gold")
    for s in (-1, 1):
        box((0.41 * s, y + 0.009, z), (0.034, 0.017, 0.52), "gold")
        box((3.22 * s, y + 0.12, z), (0.64, 0.53, 0.54), "temple")
        tuft(s * 2.98, y, z, 26, 0.58, "entry")
entities["incline"] = obj(
    "box", (0, 0.625, 18.69), (12.15, 0.21, 5.54), "dark", rot=(-15.4, 0, 0), body="static"
)
entities["landing"] = obj("box", (0, 1.28, 23.63), (12.15, 0.36, 4.74), "slab2", body="static")
for s in (-1, 1):
    box((0.41 * s, 1.465, 23.65), (0.038, 0.02, 4.74), "gold")
    for z in [21.7, 23.0, 24.0, 25.0]:
        tuft(s * 2.87, 1.46, z, 60, 0.84, "entry")
pad(0, 12, 6, 8)
pad(0, 4, 12, 8)
pad(0, -4, 6, 8)
pad(0, -17, 20, 18)
entities["sea"] = obj("water", (0, -3, 0), (750, 1, 750), "ocean", resolution=220, shadow=False)


def tree(x, y, z, h):
    col((x, y + 0.39 * h, z), (0.077 * h, 0.78 * h, 0.077 * h), "bark", tip=0.31, sides=7)
    for j in range(4):
        ht = h * u(0.45, 0.63)
        col(
            (x + u(-0.03, 0.03) * h, y + h * (0.38 + j * 0.145), z + u(-0.03, 0.03) * h),
            (h * (0.25 - j * 0.036), ht, h * (0.21 - j * 0.03)),
            "pine",
            (u(-5, 5), u(-180, 180), u(-6, 6)),
            tip=0.04,
            sides=7,
        )


def rock(x, y, z, w, h):
    col(
        (x, y + h * 0.5, z),
        (w, h, w * u(0.75, 1.16)),
        "crag" + str(rand.randrange(5)),
        (u(-11, 11), u(0, 150), u(-12, 12)),
        sides=pick([5, 6, 7]),
        tip=pick([0.45, 0.73, 0.88]),
    )


def isle(x, z, r, h):
    for j in range(32):
        angle = u(0, pi * 2)
        d = r * u(0.15, 1.14)
        rock(
            x + d * cos(angle),
            -7,
            z + d * sin(angle),
            u(0.25, 0.8) * r,
            (h + 7) * u(0.77, 1.16) * (1.0 - d / r * 0.61),
        )
    rock(x, -7, z, r * 1.45, h + 7)
    for j in range(11):
        tree(x + u(-0.49, 0.49) * r, h * 0.57, z + u(-0.49, 0.49) * r, u(2, 6))


for i in range(26):
    x = -160 + i * 13 + u(-7, 7)
    z = u(-125, -73)
    h = u(19, 64) * (0.54 if abs(x) < 36 else 1.0)
    for j in range(4):
        col(
            (x + u(-9, 9), h * 0.5 - 8, z + u(-8, 8)),
            (u(20, 43), h, u(19, 43)),
            "crag0",
            (u(-10, 10), u(0, 150), u(-21, 21)),
            tip=pick([0.07, 0.23, 0.35]),
            sides=7,
            shadow=False,
        )
for s in (-1, 1):
    for j in range(8):
        isle(s * u(38, 76), u(-62, 41), u(7, 12), u(7, 26))
    for j in range(55):
        rock(s * u(9, 32), -5, u(-30, 17), u(0.8, 4.2), u(1.6, 4.6))
    for x, z, r, h in [(13, 1, 5, 4), (22, -24, 9, 14), (27, 17, 8, 7), (12, -43, 7, 9)]:
        isle(x * s, z + u(-4, 4), r, h + u(-2, 2))
    for z in [16.5, 19, 22, 25]:
        tuft(s * u(2.95, 4.8), 0, z, 95, 1.45, "entry")
    for z in [9, 12.5, 15, -1, -5, -7]:
        tuft(s * 2.67, 0, z, 31, 0.57, "entry")
    for z in [1.3, 4.4, 7.2]:
        tuft(s * 4.95, 0, z, 72, 1.1, "court")
    for z in [-10, -14, -18, -21, -24]:
        tuft(s * u(4.6, 7.2), 0, z, 90, 1.6, "court")
    for x, z, h in [
        (5.7, 21, 8),
        (5.65, 18, 6.9),
        (4.95, 19, 4.6),
        (4.5, 2, 5.8),
        (5, 5, 4),
        (7, -12, 6),
        (8, -14, 8),
        (5, -20, 10),
    ]:
        tree(x * s, 0, z, h * u(0.82, 1.23))
    for j in range(36):
        x = u(4, 7) if j % 2 else u(6.4, 10)
        z = u(16.1, 25.6) if j % 2 else u(-23, -9)
        rock(s * x, -0.55, z, u(0.35, 1.75), u(0.35, 1.52))


def tower(x, y, z, w, h, flag=False):
    if y >= 0:
        entities["pier_" + str(len(entities))] = dict(
            kind="marker", at=[x, y + h * 0.5, z], hitbox=[w * 1.2, h, w * 1.2], body="static"
        )
    # Battered piers with narrow bronze collars and recessed panels.
    for dy, width, height, material in [
        (0.04, 1.34, 0.08, "dark"),
        (0.094, 1.22, 0.045, "marble"),
        (0.124, 1.14, 0.018, "bronze"),
        (0.18, 1.08, 0.095, "temple"),
        (0.52, 0.90, 0.60, "temple"),
        (0.83, 0.99, 0.05, "dark"),
        (0.868, 1.06, 0.018, "gold"),
        (0.91, 1.18, 0.065, "temple"),
        (0.962, 1.31, 0.058, "marble"),
        (1, 1.14, 0.018, "bronze"),
    ]:
        box((x, y + dy * h, z), (w * width, h * height, w * width), material)
    for a in (-1, 1):
        for b in (-1, 1):
            box(
                (x + a * 0.424 * w, y + 0.52 * h, z + b * 0.424 * w),
                (0.14 * w, 0.60 * h, 0.14 * w),
                "marble",
            )
        box((x, y + 0.53 * h, z + a * 0.454 * w), (0.49 * w, 0.52 * h, 0.021 * w), "dark")
        box((x, y + 0.56 * h, z + a * 0.478 * w), (0.048 * w, 0.42 * h, 0.024 * w), "bronze")
        box((x, y + 0.7 * h, z + a * 0.498 * w), (0.215 * w, 0.215 * w, 0.04 * w), "gold", (0, 0, 45))
    if flag:
        box((x, y + 0.68 * h, z + w * 0.67), (0.76 * w, 0.48 * h, 0.043), "cloth")
        for s in (-1, 1):
            box(
                (x + 0.31 * w * s, y + 0.68 * h, z + w * 0.67 + 0.03), (0.025 * w, 0.475 * h, 0.019), "gold"
            )
        box((x, y + 0.59 * h, z + w * 0.67 + 0.03), (0.31 * w, 0.31 * w, 0.037), "gold", (0, 0, 45))
        box((x, y + 0.59 * h, z + w * 0.67 + 0.057), (0.229 * w, 0.229 * w, 0.025), "cloth", (0, 0, 45))
        box((x, y + 0.732 * h, z + w * 0.67 + 0.03), (0.021 * w, 0.285 * h, 0.028), "gold")
    else:
        col((x, y + h * 1.093, z), (w * 0.86, 0.17 * h, w * 0.86), "bronze", (0, 45, 0), sides=4, tip=0.0)


for s in (-1, 1):
    tower(s * 4.54, 1.0, 19.23, 1.65, 8.7 if s == -1 else 7.25, True)
    tower(s * 4.58, 0, 4, 1.28, 5.7 if s == 1 else 4.15, True)
    tower(s * 8, 0, -17, 2.0, 12.8, True)
    tower(s * 12.1, -4, -27, 3.45, 23.6 if s == 1 else 18.0)
    for k in range(4):
        tower(s * (20.0 + k * 3.8), -4, -28 - k * 3.5, 3.66, u(18.0, 36.0), k % 2 == 0)
    for z in [15.7, 8.32, -0.38, -7.63, -11.0, -17.0]:
        x = s * (2.72 if z > -8 else 4.8)
        for y, w, h, m in [
            (0.14, 0.65, 0.28, "temple"),
            (0.52, 0.47, 0.52, "dark"),
            (0.84, 0.55, 0.13, "bronze"),
            (0.99, 0.77, 0.18, "marble"),
            (1.11, 0.61, 0.073, "gold"),
            (1.18, 0.39, 0.12, "filament"),
        ]:
            box((x, y, z), (w, h, w), m)
    for z in [12, -4]:
        entities["rail_" + str(len(entities))] = dict(
            kind="marker", at=[s * 2.82, 0.15, z], hitbox=[0.28, 0.32, 7.65], body="static"
        )
        box((s * 2.82, 0.146, z), (0.28, 0.28, 7.65), "temple")
        box((s * 2.83, 0.29, z), (0.30, 0.027, 7.65), "gold")
        for j in range(22):
            box(
                (s * u(2.3, 2.94), 0.12, z + u(-3.5, 3.5)),
                (u(0.1, 0.34), u(0.1, 0.42), u(0.1, 0.48)),
                "crag1",
                (u(-23, 23), u(0, 180), u(-18, 18)),
            )

# The heliostat.
for diameter, thick, material, dz in [
    (15.4, 0.71, "dark", 0),
    (15.49, 0.069, "gold", 0.29),
    (14.45, 0.107, "filament", 0.34),
    (13.48, 0.30, "bronze", 0.13),
    (12.58, 0.067, "filament", 0.07),
    (11.9, 0.062, "gold", 0),
]:
    entities["halo_" + str(len(entities))] = obj(
        "ring", (0, 6.38, -17 + dz), (diameter, thick, diameter), material, (90, 0, 0), sides=128
    )
for i in range(80):
    a = i * pi / 40
    r = 6.88
    box(
        (sin(a) * r, 6.38 + cos(a) * r, -16.59),
        (0.168 if i % 5 == 0 else 0.049, 0.9 if i % 5 == 0 else 0.37, 0.14),
        "gold" if i % 5 else "marble",
        (0, 0, -a * 180 / pi),
    )
    if i % 5 == 0:
        box(
            (sin(a) * 7.98, 6.38 + cos(a) * 7.98, -17),
            (0.44, 0.44, 0.28),
            "filament",
            (0, 0, 45 - a * 180 / pi),
        )
for j in range(3):
    col((0, 0.075 + j * 0.13, -17), (9 - j, 0.15, 9 - j), "temple", sides=64)
    entities["inlay_" + str(j)] = obj(
        "ring", (0, 0.15 + j * 0.13, -17), (8.64 - j, 0.042, 8.64 - j), "gold", sides=64
    )
for s in (-1, 1):
    col((0, 6.4 + s * 1.3, -17), (2.4, 2.6, 2.4), "dark", (0 if s == 1 else 180, 0, 0), sides=6, tip=0.0)
entities["iris"] = obj("ring", (0, 6.4, -15.74), (1.8, 0.096, 1.8), "filament", (90, 0, 0), sides=64)
entities["pupil"] = obj("ball", (0, 6.4, -15.66), (0.59, 0.59, 0.59), "sun")
entities["veil"] = dict(
    kind="particles", area=[7, 10, 1], at=[0, 5, -16], count=230, mat="filament", size=[0.052] * 3
)
entities["fireflies"] = dict(
    kind="particles", area=[16, 4, 34], at=[0, 0.6, 5], count=680, mat="filament", size=[0.029] * 3
)
for i in range(22):
    d = u(0.24, 0.66)
    x, y, z = u(-38, 34), u(10, 20), u(-52, -31)
    for sign in (-1, 1):
        box(
            (x + d * sign * 0.44, y, z),
            (d, d * 0.09, d * 0.33),
            "bird",
            (0, u(-16, 16), sign * pick([18, 28, -24])),
            shadow=False,
        )
cells = {
    "entry": dict(center=[0, 0, 16], radius=38, margin=7, entities={}),
    "court": dict(center=[0, 0, -12], radius=29, margin=9, entities={}),
}
for i, ((zone, kind, material, tip, sides, shadow, far), instances) in enumerate(groups.items()):
    where = entities if zone == "base" else cells[zone]["entities"]
    d = dict(
        kind="batch",
        mat=material,
        instances=instances,
        shadow=shadow,
        mesh=mesh(kind, tip=tip, sides=sides),
    )
    if far:
        d["far"] = far
    where["set_" + str(i)] = d


def chord(name, frequencies, length, gain, ambient=False):
    rate = 22050
    frames = array.array("h")
    for i in range(round(length * rate)):
        t = i / rate
        tone = 0
        for n, f in enumerate(frequencies):
            a = 2 * pi * f * t
            if ambient:
                tone += (sin(a + sin(t * 0.89 + n) * 0.4) + 0.16 * sin(a * 2.001)) * (
                    0.6 + 0.4 * sin(t * (n + 2) * 0.26 + n)
                )
            else:
                tone += (sin(a) + 0.28 * sin(a * 2.01) + 0.07 * sin(a * 4.14)) * math.exp(
                    -t * (1.8 + n * 0.3)
                )
        env = min(1, t / (1.8 if ambient else 0.018), (length - t) / (1.8 if ambient else 0.22))
        frames.append(int(30000 * gain * tone * env / len(frequencies)))
    if sys.byteorder != "little":
        frames.byteswap()
    with wave.open(str(out / "assets" / (name + ".wav")), "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        f.writeframes(frames.tobytes())


chord("tide", [73.42, 110, 146.83, 220.0, 277.18, 329.63, 493.88], 12, 0.39, True)
chord("chime", [659.25, 987.77, 1318.51], 2, 0.55)
chord("dawn", [293.66, 369.99, 440, 659.25, 880], 4, 0.68)
prefabs = {
    "seal": dict(
        kind="group",
        radius=1.58,
        motion=dict(bob=0.15, spin=[0, 34, 0], period=3.3),
        parts=[
            obj(
                "column",
                (0, s * 0.325, 0),
                (0.72, 0.65, 0.72),
                "aqua",
                (0 if s == 1 else 180, 0, 0),
                sides=5,
                tip=0,
            )
            for s in (-1, 1)
        ]
        + [
            obj("ring", (0, 0, 0), (1.58, 0.043, 1.58), "filament", (87, 15, 20), sides=48),
            obj("ring", (0, 0, 0), (1.96, 0.025, 1.96), "gold", (101, -27, -25), sides=48),
            dict(kind="particles", area=[1.24, 1.78, 1.24], lifetime=2.25, mat="aqua", count=53),
            dict(kind="light", color="#59fbee", energy=2.1, range=3.0),
        ],
    )
}
rules = {"music": dict(on="start", actions=[dict(op="sound", asset="tide", loop=True, db=-5)])}
targets = []
for i, (x, z) in enumerate([(-1.69, 14), (2.98, 4), (-1.7, -5)]):
    key = "seal" + str(i)
    targets.append(key)
    entities[key] = dict(prefab="seal", at=[x, 1.48, z])
    for j, (diam, y, mat_) in enumerate(
        [(1.47, 0.088, "dark"), (1.22, 0.21, "bronze"), (0.91, 0.34, "temple"), (0.98, 0.456, "gold")]
    ):
        entities[key + "_pad" + str(j)] = obj("column", (x, y, z), (diam, 0.145, diam), mat_, sides=10)
    rules["find" + str(i)] = dict(
        on="enter",
        target=key,
        once=True,
        actions=[
            dict(op="disable", id=key),
            dict(op="add", key="light", value=1),
            dict(op="sound", asset="chime"),
            dict(op="message", text="빛의 조각을 되찾았습니다"),
            dict(op="emit", event="gather"),
        ],
    )
entities["gate"] = dict(kind="marker", at=[0, 1, -16], radius=3.0)
entities["beacon"] = dict(
    kind="particles", at=[0, 2.5, -16], area=[3.1, 4.0, 1.2], count=320, mat="aqua", size=[0.065] * 3
)
rules["lock"] = dict(on="start", actions=[dict(op="disable", id="beacon")])
rules["ready"] = dict(
    on="gather",
    when={"light": 3},
    once=True,
    actions=[
        dict(op="enable", id="beacon"),
        dict(op="objective", text="태양의 문을 통과하세요"),
        dict(op="message", text="세 개의 빛이 하나가 되었습니다"),
    ],
)
rules["finish"] = dict(
    on="enter", target="gate", when={"light": 3}, actions=[dict(op="sound", asset="dawn"), dict(op="win")]
)
rules["fall"] = dict(on="respawn", actions=[dict(op="message", text="다시 해안으로 돌아왔습니다")])
game = dict(
    format=1,
    title="VESPER  /  조수의 정원",
    world=dict(
        spawn=[0, 1.51, 22.4],
        look=[0.7, 0],
        gravity=18,
        jump=6.7,
        speed=5.2,
        kill_y=-2.6,
        eye=1.69,
        fov=60,
        sun=[0.56, 0.33, -1],
        energy=2.12,
        fill=0.65,
        ambient="#b4d4ee",
        sunlight="#ffda99",
        zenith="#155280",
        horizon="#ffb881",
        mist="#91b5c8",
        clouds=0.53,
        fog=0.0075,
        exposure=0.88,
        scatter=0.074,
        contrast=1.13,
        saturation=1.23,
        bloom=0.145,
    ),
    hud=dict(
        chapter="V E S P E R     /     0 1",
        location="조수의 정원     •     해 질 녘",
        objective="빛의 조각 세 개를 모으세요",
        ending="태양의 문이 열렸습니다",
        counter="light",
        count=3,
        targets=targets,
        help="WASD   이동       SHIFT   달리기       SPACE   점프       F1   화면 표시",
    ),
    state=dict(light=0),
    assets={k: "assets/" + k + ".wav" for k in ("tide", "chime", "dawn")},
    prefabs=prefabs,
    materials=materials,
    entities=entities,
    cells=cells,
    rules=rules,
)
route = [
    dict(op="step", frames=20),
    dict(op="step", frames=20, move=[-1, 0]),
    dict(op="step", frames=98, move=[0, 1]),
    dict(op="assert", check={"snapshot.state.light": 1, "grounded": True}),
    dict(op="step", frames=87, move=[0, 1]),
    dict(op="step", frames=27, move=[1, 0]),
    dict(op="step", frames=28, move=[0.93, 1]),
    dict(op="step", frames=9, move=[0, 1]),
    dict(op="assert", check={"snapshot.state.light": 2}),
    dict(op="step", frames=47, move=[-1, 0]),
    dict(op="step", frames=104, move=[0, 1]),
    dict(op="assert", check={"snapshot.state.light": 3}),
    dict(op="step", frames=18, move=[1, 0]),
    dict(op="step", frames=129, move=[0, 1]),
    dict(op="assert", check={"snapshot.won": True}),
]
for name, doc in [("project", game), ("route", route)]:
    formatted = json.dumps(doc, ensure_ascii=False, indent=2)
    # Keep numeric transforms on one line for readable scene diffs.
    formatted = re.sub(
        r"\[\s*-?\d[\d.,\sEe+-]*\]",
        lambda m: "[" + " ".join(m.group()[1:-1].split()) + "]",
        formatted,
    )
    (out / (name + ".json")).write_text(formatted + "\n", encoding="utf8")
