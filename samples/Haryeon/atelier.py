"""Haryeon • Blender 4.3 procedural character atelier. Game coordinates +Y up, +Z towards audience."""

import math
import os
import random
import sys
from functools import lru_cache
from math import cos, exp, pi, sin, sqrt
from math import radians as rad
from pathlib import Path

import bpy
from mathutils import Euler, Quaternion
from mathutils import Vector as V

D = Path(__file__).resolve().parent
os.chdir(D)
A = D / "assets"
A.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 60
sc.frame_start = 1
sc.frame_end = 1051
r = random.Random(1125)
TAU = 2 * pi
ink = "171735"
black = "11112d"
hair = "242347"
sheen = "3c3967"
aqua = "15b8c9"
mint = "7afff4"
blue = "156392"
teal = "097d99"
deep = "132449"
gold = "f6bc56"
lightgold = "fff1a6"
old = "b86b39"
red = "ce193e"
rose = "ff4657"
wine = "831039"
ivory = "fff6e9"
lilac = "baafdd"
skin = "ffdbc4"
blush = "ffaf98"
pink = "ec787c"
navy = "332f5a"
white = "ffffff"
# All joints share a rest orientation. Transforms are authored in local character axes.
bone = {}


def joint(n, p, at):
    bone[n] = (p, V(at))
    return n


root = joint("Voyager", None, (0, 0.92, 0))
body = joint("Spine", root, (0, 1.0, 0))
throat = joint("Neck", body, (0, 1.404, 0))
head = joint("Head", throat, (0, 1.476, 0))


def cv(v):
    return V((v[0], -v[2], v[1]))


pts = []
faces = []
colors = []
weights = []
params = []


def vert(p, b, attr):
    pts.append(cv(p))
    weights.append(b)
    params.append(attr)
    return len(pts) - 1


def f(ids, c):
    faces.append(ids)
    colors.append(c)


def grid(b, C, m, n, fn, tag=0, wrap=True, reverse=False):
    # tag is a surface family used by the cel shader, V is its longitudinal coordinate.
    start = len(pts)
    w = n if wrap else n + 1
    for i in range(m + 1):
        v = i / m
        for j in range(w):
            u = j / n
            p = fn(v, u)
            vert(
                p,
                b(v, u) if callable(b) else b,
                tag(v, u) if callable(tag) else (tag, 1 - v),
            )
            if i and j < n:
                a = start + (i - 1) * w + j
                d = a + 1 if j + 1 < w else a + 1 - w
                ids = [a, d, d + w, a + w]
                f(ids[::-1] if reverse else ids, C(i, j) if callable(C) else C)


def lerp(a, b, v):
    return a + (b - a) * v


def evalp(rows, v):
    t = max(0, min(len(rows) - 1.000001, v * (len(rows) - 1)))
    i = int(t)
    return [lerp(a, b, t - i) for a, b in zip(rows[i], rows[i + 1])]


def atlas(idx, v, u):
    return (
        (idx % 2) * 0.5 + 0.008 + 0.484 * u,
        1 - ((idx // 2) * 0.5 + 0.006 + 0.485 * v),
    )


def loft(b, c, rows, n=28, tag=0, flute=0):
    def surface(t, u):
        row = evalp(rows, t)
        y, xrad, zrad = row[:3]
        x, z = row[3:5] if len(row) > 3 else (0, 0)
        wave = 1 + flute * t * t * cos(10 * TAU * u)
        return (x + sin(TAU * u) * xrad * wave, y, z + cos(TAU * u) * zrad * wave)

    if c in ("Night", "Cloud", "Tide", "Crimson"):
        idx = ["Cloud", "Night", "Tide", "Crimson"].index(c)

        def uv(t, u):
            v = 1 - t if rows[0][0] < rows[-1][0] else t
            return atlas(idx, v, 1 - abs(u * 2 - 1))

        grid(b, "Silk", len(rows) - 1, n, surface, uv, True, rows[0][0] > rows[-1][0])
    else:
        grid(b, c, len(rows) - 1, n, surface, tag, True, rows[0][0] > rows[-1][0])


def orb(b, c, x, y, z, w, h=None, d=None, tag=0, n=14, turn=0):
    if h is None:
        h = w
    if d is None:
        d = w

    def surface(v, u):
        phi = (v - 0.5) * (pi - 0.0001)
        a = w * sin(TAU * u) * cos(phi)
        q = h * sin(phi)
        return (
            x + a * cos(turn) - q * sin(turn),
            y + a * sin(turn) + q * cos(turn),
            z + d * cos(TAU * u) * cos(phi),
        )

    grid(b, c, max(6, n // 2), n, surface, tag)


def tube(b, c, rows, n=9, flat=1, tag=0, ref=(0, 0, 1)):
    if 3 <= len(rows) <= 10 and tag != 2:

        def spline(i, t):
            a, b, c, d = [
                rows[min(len(rows) - 1, max(i + j, 0))] for j in (-1, 0, 1, 2)
            ]
            return [
                v
                + 0.5
                * t
                * (
                    w
                    - u
                    + t * (2 * u - 5 * v + 4 * w - x + t * (3 * v - 3 * w + x - u))
                )
                for u, v, w, x in zip(a, b, c, d)
            ]

        rows = [spline(i, j / 4) for i in range(len(rows) - 1) for j in range(4)] + [
            rows[-1]
        ]
    ref = V(ref)
    axis = []
    for i, row in enumerate(rows):
        a = V(rows[max(i - 1, 0)][:3])
        d = V(rows[min(i + 1, len(rows) - 1)][:3])
        v = (d - a).normalized()
        w = v.cross(ref).normalized()
        if w.length < 0.1:
            w = v.cross(V((0, 1, 0))).normalized()
        axis.append((w, w.cross(v)))

    def surface(t, u):
        i = round(t * (len(rows) - 1))
        w, h = axis[i]
        a = TAU * u
        return V(rows[i][:3]) + (w * sin(a) + h * (cos(a) * flat)) * rows[i][3]

    grid(b, c, len(rows) - 1, n, surface, tag)


def line(b, c, a, d, w=0.002, tag=1, n=7):
    tube(b, c, [(*a, w), (*d, w)], n, tag=tag)


def band(b, c, y, xr, zr, h, z=0, x=0, tag=1):
    loft(
        b,
        c,
        [
            (y - h / 2, xr * 0.99, zr * 0.99, x, z),
            (y, xr, zr, x, z),
            (y + h / 2, xr * 0.99, zr * 0.99, x, z),
        ],
        36,
        tag,
    )


def jewel(b, x, y, z, k=1):
    orb(b, gold, x, y, z, 0.020 * k, 0.033 * k, 0.014 * k, 1, 8)
    orb(b, aqua, x, y, z + 0.006 * k, 0.015 * k, 0.025 * k, 0.012 * k, 3, 7)
    orb(
        b,
        white,
        x - 0.003 * k,
        y + 0.01 * k,
        z + 0.016 * k,
        0.003 * k,
        0.005 * k,
        0.002 * k,
        2,
        7,
    )


def flower(b, x, y, z, k):
    for j in range(2):
        for i in range(6):
            t = TAU * i / 6 + j * 0.51
            d = k * (0.021 - 0.009 * j)
            orb(
                b,
                red if j == 0 else rose,
                x + cos(t) * d,
                y + sin(t) * d,
                z + j * 0.014 * k,
                0.024 * k,
                0.015 * k,
                0.013 * k,
                0,
                10,
                t + 0.48,
            )
    for i in range(6):
        t = i * 1.047
        orb(
            b,
            lightgold,
            x + cos(t) * 0.006 * k,
            y + sin(t) * 0.006 * k,
            z + 0.029 * k,
            k * 0.004,
            tag=1,
            n=7,
        )
    orb(b, gold, x, y, z + 0.031 * k, k * 0.005, tag=1, n=8)


# Face with a shallow heart-shaped jaw, embedded whites, multi-layered luminous irises and fine calligraphic lashes.
profile = [
    (1.48, 0.0002, 0.0002, 0, 0.089),
    (1.483, 0.016, 0.014, 0, 0.081),
    (1.493, 0.038, 0.035, 0, 0.068),
    (1.508, 0.062, 0.060, 0, 0.051),
    (1.532, 0.086, 0.086, 0, 0.030),
    (1.558, 0.099, 0.104, 0, 0.015),
    (1.582, 0.108, 0.115, 0, 0.007),
    (1.607, 0.113, 0.122, 0, 0),
    (1.64, 0.121, 0.125, 0, 0),
    (1.67, 0.117, 0.121, 0, 0),
    (1.70, 0.104, 0.109, 0, 0),
    (1.734, 0.078, 0.086, 0, 0),
    (1.76, 0.028, 0.038, 0, 0),
    (1.765, 0.002, 0.003, 0, 0),
]
# The sculpt has independent weighted lid and mouth regions.
for s in [-1, 1]:
    joint("Eye" + str(s), head, (s * 0.051, 1.579, 0.111))
    orb(head, skin, s * 0.114, 1.559, 0.003, 0.021, 0.034, 0.017, 4)
    orb(head, blush, s * 0.121, 1.56, 0.014, 0.012, 0.022, 0.009, 4)
joint("Smile", head, (0, 1.533, 0.114))


def smooth(k):
    k = min(1, max(0, k))
    return k * k * (3 - 2 * k)


def splined(data, x):
    i = min(len(data) - 2, max(0, sum(x >= v[0] for v in data) - 1))
    a, b, c, d = [data[max(0, min(len(data) - 1, i + j))] for j in [-1, 0, 1, 2]]
    k = (x - b[0]) / (c[0] - b[0])
    return [
        q
        + 0.5
        * k
        * (u - p + k * (2 * p - 5 * q + 4 * u - w + k * (3 * q - 3 * u + w - p)))
        for p, q, u, w in zip(a[1:], b[1:], c[1:], d[1:])
    ]


def headPoint(t, u):
    y = 1.48 + 0.282 * t
    a = (u - 0.5) * TAU
    rx, rz, _, z = splined(profile, y)
    x = rx * sin(a)
    front = cos(a)
    if front > 0:
        nose = 0.012 * exp(
            -(((y - 1.554) / 0.012) ** 2) - (x / 0.011) ** 2
        ) + 0.006 * exp(-(((y - 1.571) / 0.022) ** 2) - (x / 0.014) ** 2)
        eye = 0.003 * exp(
            -(((y - 1.596) / 0.021) ** 2) - ((abs(x) - 0.051) / 0.031) ** 2
        )
        lip = 0.004 * exp(-(((y - 1.526) / 0.012) ** 2) - (x / 0.026) ** 2)
        z += (nose + eye + lip) * front
        front = front ** (0.68 + 0.28 * smooth((1.555 - y) / 0.058))
    return (x, y, z + rz * front)


def faceUV(v, u):
    x, y, z = headPoint(v, u)
    interp = splined(
        [
            (1.48, 0.953),
            (1.502, 0.858),
            (1.523, 0.797),
            (1.533, 0.752),
            (1.554, 0.645),
            (1.576, 0.546),
            (1.594, 0.449),
            (1.614, 0.358),
            (1.636, 0.259),
            (1.665, 0.143),
            (1.709, 0.025),
            (1.762, 0.01),
        ],
        y,
    )[0]
    if abs(u - 0.5) > 0.256:
        return (0.002, 1 - interp)
    lim = 0.497
    d = abs(x)
    # A slight arc keeps the irises looking forward on the sculpt.
    eyes = (
        0.088 * min(1, d / 0.019)
        + 4.47 * max(0, d - 0.019)
        + 0.032 * smooth((d - 0.082) / 0.027)
    )
    dx = min(lim, lerp(eyes, 4.52 * d, smooth((1.572 - y) / 0.02)))
    return (
        0.50 + math.copysign(dx, x),
        1
        - interp
        - 0.013
        * smooth((d - 0.045) / 0.037)
        * smooth((y - 1.564) / 0.014)
        * smooth((1.629 - y) / 0.01),
    )


sys.path.insert(0, str(D))
from dynamics import Strip, write_rig  # noqa: E402

strips = []


def chain(name, base, path, kind, count):
    obj = Strip(
        joint,
        name,
        base,
        [path(j / count)[:3] for j in range(count + 1)],
        kind,
        len(strips),
    )
    strips.append(obj)
    return obj


def cat(data, t):
    n = len(data) - 1
    return splined([(i / n, *p) for i, p in enumerate(data)], t)


def samples(rows, n=30):
    return [cat(rows, i / n) for i in range(n + 1)]


def expression(t, u):
    x, y, z = headPoint(t, u)
    if abs(u - 0.5) > 0.25:
        return head
    s = str(1 if x >= 0 else -1)
    brows = (
        smooth((abs(x) - 0.002) / 0.014)
        * smooth((0.116 - abs(x)) / 0.02)
        * smooth((y - 1.61) / 0.012)
        * smooth((1.657 - y) / 0.02)
    )
    eye = (
        smooth((abs(x) - 0.005) / 0.01)
        * smooth((0.112 - abs(x)) / 0.019)
        * smooth((y - 1.554) / 0.016)
        * smooth((1.617 - y) / 0.013)
        * (1 - brows)
    )
    jaw = 0.55 * smooth((1.54 - y) / 0.028)
    return {
        head: max(0, 1 - brows - eye - jaw),
        "Brow" + s: brows,
        "Eye" + s: eye,
        "Jaw": jaw,
    }


joint("Jaw", head, (0, 1.55, 0.014))


def cleanUV(v, u):
    a, b = faceUV(v, u)
    if 1 - b > 0.709:
        b = 1 - (0.709 - 0.013 * smooth(((1 - b) - 0.709) / 0.226))
    return a, b


grid(expression, "Portrait", 113, 152, headPoint, cleanUV, False)


def surfaceZ(x, y):
    radius = splined(profile, y)[0]
    return headPoint(
        (y - 1.48) / 0.282, 0.5 + math.asin(min(0.999, max(-0.999, x / radius))) / TAU
    )[2]


# Real moving lids cover a stationary iris. The lash edge remains thick at full closure.
for s in [-1, 1]:
    sh = str(s)
    joint("Brow" + sh, head, (0.053 * s, 1.63, 0.11))
    upper = joint("Lid" + sh, head, (0.052 * s, 1.609, 0.121))
    lower = joint("Under" + sh, head, (0.052 * s, 1.569, 0.115))
    for top, jname in [(True, upper), (False, lower)]:

        def lid(t, u):
            x = 0.009 + 0.097 * u
            dy = sin(u * pi)
            base = 1.576 + 0.003 * u - 0.003 * dy
            y = base + (0.036 if top else -0.013) * dy**0.66
            # Hidden when open, pushed forward into contact when closing.
            y = lerp(y, 1.626 if top else 1.558, t)
            z = surfaceZ(x, y) - 0.00076 - 0.0016 * t
            return (s * x, y, z)

        def lidweight(t, u):
            w = sin(pi * u) ** 0.66 * (1 - t**1.65)
            return {head: 1 - w, jname: w}

        grid(
            lidweight,
            "Portrait",
            10,
            40,
            lid,
            lambda t, u: (
                0.5 + 0.035 * s * u,
                0.61 + 0.036 * t if top else 0.45 - 0.017 * t,
            ),
            False,
            top != (s > 0),
        )

    def lash(t, u):
        x = 0.014 + 0.087 * t
        y = 1.576 + 0.003 * t - 0.003 * sin(pi * t) + 0.0355 * sin(pi * t) ** 0.66
        return x * s, y, surfaceZ(x, y) - 0.00103

    def lashW(t, u):
        w = sin(pi * t) ** 0.66
        return {head: 1 - w, upper: w}

    tube(
        lashW,
        "291734",
        [
            (
                *lash(i / 40, 0),
                0.00006 + 0.0024 * sin(pi * i / 40) ** 0.67 * (0.59 + i / 40),
            )
            for i in range(41)
        ],
        8,
        0.5,
        2,
    )
    for j in range(4):
        t = 0.705 + j * 0.045
        x, y, z = lash(t, 0)
        tube(
            lashW(t, 0),
            "291734",
            [
                (x, y, z, 0.0016),
                (x + s * 0.005, y + 0.001, z - 0.003, 0.001),
                (x + s * 0.012, y + 0.006, z - 0.009, 0.0001),
            ],
            6,
            0.51,
            2,
        )
# Animated arched smile with separate corners, ivory upper teeth and a warm tongue.
for s in [-1, 1]:
    joint("Cheek" + str(s), head, (s * 0.027, 1.533, 0.11))


def lip(v, u):
    a = u * 2 - 1
    soft = 1 - a * a
    x = a * 0.028
    y = 1.533 + soft * (-0.0017 - 0.0015 * v)
    z = surfaceZ(x, y) + 0.00155
    return (x, y, z)


def lipskin(v, u):
    a = abs(2 * u - 1)
    c = a**2.45
    return {
        "Smile": (1 - c) * v,
        head: (1 - c) * (1 - v),
        "Cheek" + str(1 if u >= 0.5 else -1): c,
    }


def inlay(color, lower, upper, depth):
    def layer(v, u):
        x, y, z = lip(lerp(lower(u), upper(u), v), u)
        return x, y, z + depth

    grid(
        lambda v, u: lipskin(lerp(lower(u), upper(u), v), u),
        color,
        6,
        36,
        layer,
        2,
        False,
        True,
    )


inlay("8b2733", lambda u: 0, lambda u: 1, 0)
inlay(
    "ffeddf",
    lambda u: 0.018,
    lambda u: (
        0.024
        + 0.099 * sin(pi * u)
        + 0.081 * (exp(-(((u - 0.16) / 0.06) ** 2)) + exp(-(((u - 0.84) / 0.06) ** 2)))
    ),
    0.00041,
)
inlay(
    "ee8174", lambda u: 0.991 - 0.465 * (sin(pi * u) ** 2.06), lambda u: 0.99, 0.00053
)
for edge in [0, 1]:
    tube(
        lambda v, u: lipskin(edge, v),
        "51182c" if not edge else "c15a5a",
        [(*lip(edge, i / 40), 0.00079 if not edge else 0.0004) for i in range(41)],
        6,
        0.78,
        2,
    )
# Slight return to the jaw, visible at grazing angles.
for edge in (0, 1):

    def skinEdge(t, u):
        x, y, z = lip(edge, u)
        return x, y, z - 0.007 * t

    grid(
        lambda t, u: lipskin(edge, u),
        "e69286" if edge else "762f33",
        2,
        36,
        skinEdge,
        2,
        False,
    )


# Soft hair cards with volumetric, lenticular cross sections. UV.x stores the family and transverse position.
def cap(v, u):
    a = TAU * u
    t = 0.001 + v * (1.024 + 1.32 * (1 - cos(a)) * 0.5 + 0.05 * sin(a * 5))
    return (
        0.139 * sin(t) * sin(a),
        1.622 + 0.167 * cos(t),
        0.147 * sin(t) * cos(a) - 0.016,
    )


grid(head, ink, 27, 64, cap, 5, True, True)


def lock(b, rows, c=hair, thin=0.44, end=0, fine=True, n=32):
    path = samples(rows, n) if len(rows) < 12 else rows
    tube(
        b,
        c,
        path,
        14 if fine else 10,
        thin,
        lambda t, u: (7 + end + 0.45 * (1 + sin(TAU * u)), 1 - t),
    )
    if fine:
        for dx, col in [(-0.62, "393658"), (0.73, "171830")]:
            lip = []
            for i, (x, y, z, w) in enumerate(path):
                tangent = V(path[min(len(path) - 1, i + 1)][:3]) - V(
                    path[max(i - 1, 0)][:3]
                )
                delta = tangent.normalized().cross(V((0, 0, 1))).normalized()
                e = V((x, y, z)) + w * (
                    delta * dx + V((0, 0, thin * sqrt(1 - dx * dx)))
                )
                lip.append((*e, max(0.00003, w * 0.019)))
            tube(b, col, lip, 5, 0.44, lambda t, u: (7 + end + 0.15, 1 - t))


# Side part, long brush-like points and a softly curved line at the temples.
for s in (-1, 1):
    for i in range(8):
        a = (1.09 + i * 0.285) * s
        start = (0.009, 1.776, -0.023, 0.017)
        lock(
            head,
            [
                start,
                (0.097 * sin(a), 1.745, 0.096 * cos(a) - 0.017, 0.038),
                (0.128 * sin(a), 1.658, 0.131 * cos(a) - 0.017, 0.044),
                (0.132 * sin(a), 1.579, 0.13 * cos(a) - 0.023, 0.032),
                (0.112 * sin(a), 1.506, 0.098 * cos(a) - 0.034, 0.021),
                (0.146 * sin(a), 1.472 + 0.03 * sin(i), 0.12 * cos(a) - 0.035, 0.0002),
            ],
            hair if i % 2 else ink,
            0.65,
            0,
            False,
            19,
        )
    for j in range(3):
        rows = [
            (0.016, 1.751, -0.018, 0.008),
            (0.066 * s, 1.731, 0.07 - j * 0.022, 0.038),
            (0.106 * s, 1.67, 0.088 - j * 0.031, 0.032),
            ((0.115 + j * 0.012) * s, 1.6, 0.078 - j * 0.025, 0.018),
            ((0.099 + j * 0.021) * s, 1.545, 0.093 - j * 0.039, 0.014),
            ((0.098 + j * 0.023) * s, 1.513 - j * 0.011, 0.103 - j * 0.038, 0.008),
            ((0.078 + j * 0.031) * s, 1.5 - j * 0.022, 0.12 - j * 0.03, 0.0001),
        ]
        b = (
            chain("Temple%d.%d." % (s, j), head, lambda v: cat(rows, v), "fringe", 3)
            if j != 1
            else head
        )
        lock(b, rows, [hair, "1b1b37", hair][j], 0.57)
    for i in range(2):
        rows = [
            (0.122 * s, 1.613, 0.019, 0.011),
            (0.127 * s, 1.552, 0.021 - i * 0.02, 0.021),
            (0.151 * s, 1.486, 0.041 + i * 0.009, 0.016),
            (0.13 * s, 1.431 - i * 0.01, 0.063 + i * 0.026, 0.014),
            (0.157 * s, 1.384 - i * 0.02, 0.075, 0.01),
            (0.216 * s, 1.341, 0.09, 0.006),
            (0.24 * s, 1.36, 0.091, 0.0001),
        ]
        b = chain("Wisp%d.%d." % (s, i), head, lambda v: cat(rows, v), "fringe", 4)
        lock(b, rows, hair, 0.44, 2, True)
    # Filigree earrings and articulated tassels
    ex = 0.136 * s
    rows = [
        (0.119 * s, 1.555, 0.039),
        (ex, 1.507, 0.081),
        (ex, 1.464, 0.085),
        (s * 0.144, 1.395, 0.09),
    ]
    e = chain("Earring%d." % s, head, lambda t: cat(rows, t), "drop", 3)
    line(e, gold, rows[0], rows[1], 0.0017)
    orb(e(0), gold, *rows[0], 0.008, tag=1)
    for i in (-1, 1):
        tube(
            e(0.41),
            gold,
            [
                (ex, 1.52, 0.082, 0.001),
                (ex + 0.012 * i, 1.49, 0.084, 0.002),
                (ex, 1.458, 0.086, 0.0008),
            ],
            7,
            tag=1,
        )
    jewel(e(0.53), ex, 1.485, 0.086, 0.39)
    for k in range(5):
        tube(
            lambda t, u: e(0.61 + 0.39 * t),
            [red, wine, rose][k % 3],
            [
                (ex, 1.457, 0.085, 0.001),
                (ex + 0.006 * cos(2 * k), 1.416, 0.09 + 0.006 * sin(2 * k), 0.0039),
                (
                    s * 0.145 + 0.013 * cos(2 * k),
                    1.391 + 0.006 * cos(k),
                    0.09 + 0.008 * sin(2 * k),
                    0.0002,
                ),
            ],
            6,
            0.7,
        )
for s in (-1, 1):
    for j in range(3):
        x = 0.026
        top = 1.793 - 0.013 * j
        rows = [
            (x, 1.746, -0.061, 0.004),
            (x + 0.046 * s, top - 0.021, 0.018, 0.029),
            (x + 0.081 * s, top - 0.059, 0.074, 0.035),
            (0.128 * s, 1.663 + 0.008 * j, 0.089 - 0.013 * j, 0.024),
            (0.128 * s, 1.608 + 0.007 * j, 0.073 - 0.013 * j, 0.015),
            ((0.154 + j * 0.008) * s, 1.566, 0.044 - j * 0.021, 0.0001),
        ]
        lock(head, rows, [hair, ink, "23223e"][j], 0.59)


# Many unequal locks share each chain. The profile is raised at the part and concave at the tips.
def ribbon(b, controls, tint, depth=0.39, fine=True, family=0):
    steps = 40 if family and len(controls) > 20 else 36
    path = samples(controls, steps)
    frames = []
    for i, p in enumerate(path):
        t = i / steps
        az = (V(path[min(i + 1, steps)][:3]) - V(path[max(i - 1, 0)][:3])).normalized()
        side = az.cross(V((0, 0, 1))).normalized()
        if frames and side.dot(frames[-1][0]) < 0:
            side = -side
        side = Quaternion(az, 0.35 * sin(t * 4.6 + 2 * controls[-1][0])) @ side
        normal = side.cross(az).normalized()
        if normal.z < 0:
            normal = -normal
        frames.append((side, normal))

    def point(i, s, n):
        side, normal = frames[i]
        px, py, pz, w = path[i]
        return (
            V((px, py, pz)) + side * (s * w) + normal * (n * w * depth * (1 - 0.22 * s))
        )

    def band(t, u):
        return point(round(t * steps), sin(TAU * u), cos(TAU * u))

    grid(
        b,
        tint,
        steps,
        16,
        band,
        lambda t, u: (7 + family + 0.45 * (1 + sin(TAU * u)), 1 - t),
    )
    if not fine:
        return
    for k, offset in enumerate([-0.92, -0.57, 0.45, 0.81]):
        micro = []
        for i, p in enumerate(path):
            t = i / steps
            s = offset + 0.036 * sin(t * 5 + k)
            centre = point(i, s, sqrt(1 - s * s) * 1.01)
            micro.append((*centre, max(0.000025, p[3] * (0.009 if k != 1 else 0.016))))
        tube(
            b,
            ["121128", "78658b", "1b1931", "3b375b"][k],
            micro,
            4,
            0.29,
            lambda t, u: (7 + family + 0.33, 1 - t),
        )


def streamLock(name, path, tint=hair, depth=0.42, kind="bang", fine=True, family=0):
    b = chain(name, head, lambda t: cat(path, t), kind, 5)
    ribbon(b, path, tint, depth, fine, family)
    return b


# Swooping side bang in front of the ear and behind the flower.
sweeps = [
    [
        (0.028, 1.744, 0.04, 0.002),
        (0.034, 1.746, 0.092, 0.021),
        (0.053, 1.701, 0.135, 0.026),
        (0.077, 1.642, 0.137, 0.024),
        (0.104, 1.603, 0.125, 0.017),
        (0.141, 1.583, 0.099, 0.012),
        (0.167, 1.603, 0.076, 0.00008),
    ],
    [
        (0.028, 1.745, 0.052, 0.004),
        (0.057, 1.727, 0.101, 0.026),
        (0.078, 1.689, 0.122, 0.025),
        (0.106, 1.642, 0.124, 0.023),
        (0.144, 1.609, 0.089, 0.018),
        (0.181, 1.585, 0.056, 0.006),
        (0.2, 1.598, 0.03, 0.00007),
    ],
    [
        (0.036, 1.744, 0.045, 0.005),
        (0.09, 1.712, 0.073, 0.031),
        (0.113, 1.659, 0.089, 0.032),
        (0.133, 1.591, 0.083, 0.017),
        (0.161, 1.555, 0.065, 0.014),
        (0.194, 1.54, 0.043, 0.005),
        (0.212, 1.553, 0.025, 0.0001),
    ],
    [
        (0.025, 1.731, 0.077, 0.0001),
        (0.027, 1.713, 0.114, 0.006),
        (0.036, 1.674, 0.145, 0.006),
        (0.051, 1.641, 0.153, 0.004),
        (0.068, 1.623, 0.147, 0.00002),
    ],
    [
        (0.022, 1.749, 0.031, 0.001),
        (-0.036, 1.763, 0.086, 0.033),
        (-0.097, 1.728, 0.097, 0.039),
        (-0.132, 1.637, 0.095, 0.033),
        (-0.184, 1.611, 0.071, 0.017),
        (-0.215, 1.581, 0.065, 0.010),
        (-0.216, 1.559, 0.071, 0.005),
        (-0.198, 1.548, 0.075, 0.00004),
    ],
    [
        (0.026, 1.744, 0.038, 0.001),
        (-0.026, 1.757, 0.095, 0.029),
        (-0.083, 1.711, 0.14, 0.031),
        (-0.101, 1.665, 0.138, 0.023),
        (-0.142, 1.628, 0.117, 0.016),
        (-0.185, 1.598, 0.058, 0.009),
        (-0.2, 1.614, 0.039, 0.0001),
    ],
    [
        (0.027, 1.74, 0.061, 0.002),
        (-0.003, 1.757, 0.111, 0.015),
        (-0.046, 1.716, 0.145, 0.024),
        (-0.074, 1.683, 0.149, 0.015),
        (-0.08, 1.649, 0.137, 0.008),
        (-0.071, 1.624, 0.131, 0.00002),
    ],
    [
        (0.031, 1.731, 0.055, 0.0003),
        (-0.002, 1.743, 0.108, 0.019),
        (-0.03, 1.706, 0.153, 0.025),
        (-0.032, 1.663, 0.151, 0.019),
        (-0.025, 1.634, 0.148, 0.010),
        (-0.007, 1.604, 0.137, 0.00002),
    ],
    [
        (0.026, 1.739, 0.066, 0.0002),
        (0.001, 1.724, 0.122, 0.012),
        (-0.018, 1.684, 0.151, 0.014),
        (-0.02, 1.649, 0.157, 0.011),
        (-0.006, 1.622, 0.143, 0.004),
        (0.008, 1.606, 0.132, 0.00005),
    ],
    [
        (0.027, 1.733, 0.071, 0.0002),
        (0.006, 1.716, 0.123, 0.008),
        (-0.004, 1.678, 0.154, 0.004),
        (-0.001, 1.633, 0.152, 0.002),
        (0.014, 1.603, 0.144, 0.00001),
    ],
]
for j, path in enumerate(sweeps):
    b = streamLock(
        "Fringe%d." % j,
        path,
        [
            "29243e",
            "25213e",
            "1a1731",
            "211a36",
            "211e34",
            "242139",
            "25203c",
            "2c2646",
            "29233f",
            "181428",
        ][j],
        0.36,
    )
    if j == 4:
        for k in [-1, 1]:
            ribbon(
                b,
                [
                    (0.027, 1.745, 0.053, 0.0002),
                    (0.014, 1.789, 0.067, 0.0037),
                    (-0.036, 1.809 + 0.009 * k, 0.073, 0.0031),
                    (-0.102, 1.794 + 0.012 * k, 0.086, 0.002),
                    (-0.154, 1.736, 0.112 + 0.008 * k, 0.0018),
                    (-0.166, 1.706 + 0.017 * k, 0.112, 0.00088),
                    (-0.141, 1.692 + 0.014 * k, 0.101, 0.00009),
                ],
                "2e284a",
                0.66,
                False,
            )
    if j in (0, 2, 4, 5, 7, 8):
        for offset in (-1, 1):
            fine = [
                (
                    x + offset * (0.007 + 0.008 * (i / (len(path) - 1)) ** 2),
                    y + 0.007 * offset,
                    z + 0.004,
                    0.00002 + 0.044 * w,
                )
                for i, (x, y, z, w) in enumerate(path)
            ]
            ribbon(b, fine, ink, 0.59, False)
for j in range(3):
    path = [
        (0.028, 1.75, 0.028, 0.0001),
        (-0.006, 1.794 - 0.009 * j, 0.069, 0.0041),
        (-0.083, 1.783, 0.096 + 0.009 * j, 0.0031),
        (-0.153, 1.72 + 0.018 * j, 0.071, 0.0024),
        (-0.188, 1.68 + 0.02 * j, 0.055, 0.0017),
        (-0.172, 1.642 + 0.021 * j, 0.052, 0.0011),
        (-0.134, 1.633 + 0.02 * j, 0.061, 0.00008),
    ]
    streamLock("Arc%d." % j, path, hair, 0.65, "fringe", False)
for j in range(3):
    s = 1 if j != 1 else -1
    path = [
        (s * 0.085, 1.686, 0.07, 0.001),
        (0.108 * s, 1.637, 0.093, 0.016),
        (0.11 * s, 1.589, 0.093, 0.014),
        (0.103 * s, 1.568 - 0.021 * j, 0.110, 0.011),
        (0.087 * s, 1.544 - 0.024 * j, 0.119, 0.006),
        (0.062 * s, 1.549 - 0.022 * j, 0.122, 0.00007),
    ]
    lock = streamLock("CheekLock%d." % j, path, "1a1932", 0.53, "fringe")
    if j < 2:
        ribbon(
            lock,
            [
                (0.086 * s, 1.682, 0.081, 0.001),
                (0.117 * s, 1.639, 0.086, 0.003),
                (0.123 * s, 1.577, 0.091, 0.0023),
                (0.115 * s, 1.545 - 0.016 * j, 0.088, 0.0019),
                (0.094 * s, 1.527 - 0.016 * j, 0.104, 0.0014),
                (0.076 * s, 1.534 - 0.017 * j, 0.113, 0.00004),
            ],
            "211c39",
            0.59,
            False,
        )
for i in range(4):
    h = 1.581 - 0.014 * i
    path = [
        (-0.099, 1.638, 0.013, 0.014),
        (-0.127, h + 0.023, 0.006, 0.024),
        (-0.166, h, 0.013, 0.023),
        (-0.176 + 0.007 * i, h - 0.035, 0.059, 0.017),
        (-0.146, h - 0.053, 0.073, 0.008),
        (-0.132 + 0.006 * i, h - 0.04, 0.072, 0.0001),
    ]
    streamLock("Curl%d." % i, path, ink, 0.6, "fringe", False, 2)


# Camellia, gilt comb and a small repoussé swallow
def camellia(b, x, y, z, k):
    for j in range(3):
        for i in range(6):
            ang = TAU * i / 6 + j * 0.57

            def petal(t, u):
                a = ang + (u - 0.5) * (1.68 - 0.57 * t) + 0.41 * t
                radius = (
                    (0.006 + 0.046 * t)
                    * (1 - 0.235 * j)
                    * (1 - 0.175 * (2 * u - 1) ** 2)
                )
                return (
                    x + k * radius * cos(a),
                    y + k * radius * sin(a),
                    z
                    + k
                    * (
                        0.013 * j
                        + 0.013 * t
                        + 0.006 * cos(TAU * u) * t
                        + 0.004 * sin(4 * pi * u) * t * t
                    ),
                )

            grid(b, ["971329", "d40e23", "eb222e"][j], 6, 9, petal, 0, False)
    for i in range(15):
        a = TAU * i / 15
        orb(
            b,
            lightgold,
            x + 0.008 * k * cos(a),
            y + 0.007 * k * sin(a),
            z + 0.044 * k,
            k * (0.0017 + 0.001 * (i % 2)),
            tag=1,
            n=7,
        )
    orb(b, gold, x, y, z + 0.042 * k, k * 0.0066, tag=1, n=8)


camellia(head, 0.139, 1.674, 0.133, 1.31)
for j in range(6):
    tube(
        head,
        gold,
        [
            (0.118, 1.685, 0.094, 0.001),
            (0.137 + 0.004 * j, 1.678 + 0.005 * j, 0.098, 0.006),
            (0.137 + 0.009 * j, 1.645 + 0.008 * j, 0.089, 0.0002),
        ],
        8,
        0.47,
        1,
    )
# The flying bird sits proud of the camellia on a branch of gold filigree.
for j in range(7):
    u = j / 6
    tube(
        head,
        gold if j % 2 else lightgold,
        [
            (0.182, 1.66, 0.126, 0.001),
            (0.197, 1.691, 0.153, 0.007),
            (0.205 + u * 0.035, 1.715 - u * 0.031, 0.148, 0.006),
            (0.219 + 0.04 * u, 1.756 - u * 0.074, 0.126, 0.00009),
        ],
        8,
        0.44,
        1,
    )
tube(
    head,
    lightgold,
    [
        (0.141, 1.692, 0.157, 0.00005),
        (0.16, 1.683, 0.162, 0.007),
        (0.18, 1.658, 0.158, 0.010),
        (0.2, 1.641, 0.143, 0.007),
        (0.229, 1.635, 0.127, 0.00012),
    ],
    10,
    0.65,
    1,
)
for i in range(4):
    tube(
        head,
        gold,
        [
            (0.184, 1.651, 0.158, 0.001),
            (0.2, 1.636, 0.157, 0.004),
            (0.216 + i * 0.007, 1.62 - 0.004 * i, 0.136, 0.003),
            (0.236 + i * 0.009, 1.61 - 0.011 * i, 0.104, 0.00002),
        ],
        7,
        0.69,
        1,
    )
for j in range(5):
    tube(
        head,
        lightgold if j % 2 else old,
        [
            (0.118, 1.669, 0.124, 0.002),
            (0.135 + j * 0.006, 1.64, 0.136, 0.007),
            (0.147 + j * 0.01, 1.602 + 0.008 * j, 0.128, 0.0001),
        ],
        8,
        0.52,
        1,
    )
# Braided gold along the sweeping part, with an enamel bud and fine stamen tips.
for i in (-1, 1):
    tube(
        head,
        old,
        [
            (0.031, 1.747, 0.091, 0.0006),
            (0.054, 1.736, 0.126, 0.003),
            (0.086, 1.703, 0.151, 0.0035),
            (0.113, 1.664, 0.153, 0.003),
            (0.148, 1.625, 0.116, 0.0007),
        ],
        8,
        0.49,
        1,
    )
    tube(
        head,
        lightgold,
        [
            (0.031, 1.747, 0.091, 0.0005),
            (0.054 + i * 0.002, 1.736, 0.128, 0.001),
            (0.086 + i * 0.002, 1.703, 0.153, 0.001),
            (0.113 + i * 0.002, 1.664, 0.154, 0.001),
            (0.148, 1.625, 0.116, 0.0002),
        ],
        6,
        0.5,
        1,
    )
    tube(
        head,
        gold,
        [
            (0.124, 1.69, 0.115, 0.005),
            (0.101 + i * 0.011, 1.747, 0.106, 0.009),
            (0.083 + i * 0.021, 1.781, 0.065, 0.00015),
        ],
        8,
        0.49,
        1,
    )
    tube(
        head,
        teal,
        [
            (0.121, 1.692, 0.12, 0.004),
            (0.112 + 0.006 * i, 1.739, 0.117, 0.008),
            (0.106 + i * 0.017, 1.754, 0.093, 0.0001),
        ],
        8,
        0.57,
        3,
    )
for i in range(13):
    t = i / 13
    orb(
        head,
        gold,
        0.041 + 0.066 * t,
        1.748 - 0.079 * t,
        0.124 + 0.029 * sin(t * pi * 0.77),
        0.0029,
        0.006,
        0.0022,
        1,
        7,
        0.99 if i % 2 else -0.34,
    )

# Six independently simulated S-curves, navy outside, turquoise lining.
paths = [
    [
        (0.01, 1.752, -0.118),
        (0.097, 1.846, -0.189),
        (0.252, 1.832, -0.218),
        (0.452, 1.742, -0.242),
        (0.683, 1.754, -0.299),
        (0.873, 1.725, -0.311),
        (1.006, 1.563, -0.261),
        (0.945, 1.397, -0.232),
        (0.746, 1.384, -0.198),
    ],
    [
        (0.01, 1.755, -0.119),
        (0.157, 1.798, -0.185),
        (0.27, 1.761, -0.222),
        (0.451, 1.645, -0.26),
        (0.66, 1.734, -0.282),
        (0.829, 1.715, -0.286),
        (0.963, 1.54, -0.265),
        (0.925, 1.302, -0.217),
        (1.004, 1.169, -0.208),
        (1.106, 1.24, -0.251),
    ],
    [
        (0, 1.742, -0.126),
        (0.157, 1.755, -0.219),
        (0.339, 1.611, -0.301),
        (0.506, 1.552, -0.347),
        (0.741, 1.633, -0.338),
        (0.86, 1.526, -0.283),
        (0.797, 1.333, -0.239),
        (0.814, 1.158, -0.166),
        (0.935, 1.015, -0.174),
        (1.033, 1.091, -0.193),
    ],
    [
        (0, 1.74, -0.12),
        (0.149, 1.78, -0.191),
        (0.297, 1.686, -0.181),
        (0.348, 1.509, -0.178),
        (0.447, 1.405, -0.144),
        (0.603, 1.458, -0.183),
        (0.686, 1.544, -0.23),
        (0.632, 1.596, -0.219),
    ],
    [
        (0, 1.752, -0.127),
        (0.141, 1.849, -0.183),
        (0.321, 1.862, -0.25),
        (0.499, 1.787, -0.233),
        (0.722, 1.871, -0.199),
        (0.923, 1.795, -0.159),
        (1.005, 1.678, -0.142),
        (0.941, 1.598, -0.1),
        (0.832, 1.596, -0.134),
    ],
    [
        (0, 1.751, -0.111),
        (0.147, 1.788, -0.15),
        (0.291, 1.646, -0.228),
        (0.315, 1.504, -0.238),
        (0.414, 1.364, -0.22),
        (0.605, 1.316, -0.232),
        (0.761, 1.413, -0.19),
        (0.82, 1.535, -0.202),
    ],
]
for j, path in enumerate(paths):
    b = chain(
        "Silk" if not j else "Wave%d." % j, head, lambda t: cat(path, t), "tail", 7
    )
    for i in range(5):
        w = [0.087, 0.08, 0.057, 0.044, 0.015, 0.021][j]
        work = []
        for k in range(46):
            t = k / 45
            x, y, z = cat(path, t)
            r = (
                w
                * (0.87 + 0.25 * sin(2.2 * pi * t) ** 2)
                * (1 - t**2.63) ** 1.52
                * (0.03 + 0.97 * smooth(t / 0.128))
            )
            off = [0.0, -0.65, 0.69, -1.06, 1.09][i] * w * sin(t * pi * 0.91) ** 0.59
            wave = sin(12 * t + i + j) * t * (0.020 if i < 3 else 0.048)
            work.append(
                (
                    x + off * sin(7 * t) + wave * 0.48,
                    y + off + wave - 0.145 * t,
                    z + 0.56 * off + 0.017 * sin(j + i + 9 * t),
                    max(0.00012, r * [1, 0.59, 0.31, 0.071, 0.042][i]),
                )
            )
        ribbon(
            b,
            work,
            [hair, ink, "27253e", ink, sheen][i],
            0.41,
            i < 2,
            [1, 2, 2, 1, 1, 2][j],
        )
for j in range(2):
    rows = [
        (0.114, 1.694, 0.093),
        (0.194, 1.637, -0.016),
        (0.263, 1.503 + 0.019 * j, -0.069),
        (0.378, 1.466 + 0.088 * j, -0.053),
        (0.457, 1.528 + 0.074 * j, -0.09),
        (0.518, 1.526 + 0.064 * j, -0.11),
        (0.59, 1.492 + 0.044 * j, -0.13),
    ]
    b = chain("Thread%d." % j, head, lambda v: cat(rows, v), "ribbon", 6)
    tube(
        b,
        red,
        [
            (*a, 0.0041 if v < 24 else 0.011 * (1 - 0.9 * (v - 24) / 6))
            for v, a in enumerate(samples(rows))
        ],
        8,
    )
    orb(b(0.661), aqua, *rows[4], 0.012, tag=3)
    orb(b(0.8), gold, *rows[5], 0.009, tag=1)

# Tunic, collar, wrap sash and a pleated overskirt
loft(
    lambda t, u: {
        body: 1 - smooth((t - 0.55) / 0.39),
        throat: 0.66 * smooth((t - 0.55) / 0.39),
        head: 0.34 * smooth((t - 0.55) / 0.39),
    },
    skin,
    [
        (1.309, 0.114, 0.067),
        (1.392, 0.078, 0.058),
        (1.423, 0.046, 0.045),
        (1.446, 0.042, 0.041),
        (1.463, 0.041, 0.040),
        (1.481, 0.043, 0.042),
        (1.512, 0.045, 0.044),
        (1.550, 0.046, 0.044),
    ],
    32,
    4,
)
loft(
    body,
    "Cloud",
    [
        (0.942, 0.151, 0.104),
        (0.985, 0.148, 0.099),
        (1.032, 0.126, 0.087),
        (1.113, 0.116, 0.085),
        (1.152, 0.123, 0.093),
        (1.182, 0.135, 0.101, 0, 0.006),
        (1.215, 0.15, 0.113, 0, 0.012),
        (1.246, 0.161, 0.124, 0, 0.019),
        (1.266, 0.166, 0.12, 0, 0.021),
        (1.295, 0.167, 0.117, 0, 0.018),
        (1.326, 0.17, 0.095, 0, 0.009),
        (1.349, 0.182, 0.091),
        (1.376, 0.154, 0.077),
        (1.397, 0.119, 0.062),
        (1.426, 0.06, 0.058),
    ],
    44,
)
loft(
    body,
    "Night",
    [
        (1.324, 0.154, 0.114, 0, 0.006),
        (1.365, 0.137, 0.101),
        (1.397, 0.112, 0.071),
        (1.424, 0.06, 0.056),
        (1.464, 0.061, 0.058),
    ],
    44,
)
band(body, gold, 1.463, 0.062, 0.059, 0.005)
band(body, gold, 1.422, 0.073, 0.062, 0.005)
for s in [-1, 1]:
    path = [
        (s * 0.039, 1.429, 0.04),
        (s * 0.094, 1.39, 0.053),
        (s * 0.116, 1.356, 0.086),
        (s * 0.082, 1.343, 0.108),
        (s * 0.027, 1.321, 0.123),
        (0, 1.307, 0.131),
    ]
    tube(body, gold, [(*p, 0.0037) for p in path], 8, 0.67, 1)
    tube(
        body,
        navy,
        [
            (s * 0.066, 1.416, 0.019, 0.021),
            (s * 0.117, 1.391, 0.033, 0.022),
            (s * 0.128, 1.364, 0.051, 0.019),
            (s * 0.133, 1.332, 0.076, 0.015),
            (s * 0.125, 1.292, 0.102, 0.013),
            (s * 0.117, 1.254, 0.111, 0.011),
            (s * 0.094, 1.211, 0.105, 0.009),
            (s * 0.077, 1.158, 0.082, 0.004),
        ],
        11,
        0.41,
    )
    tube(
        body,
        gold,
        [
            (s * 0.149, 1.37, 0.071, 0.002),
            (s * 0.151, 1.319, 0.072, 0.004),
            (s * 0.151, 1.255, 0.075, 0.006),
            (s * 0.123, 1.198, 0.069, 0.004),
            (s * 0.07, 1.154, 0.082, 0.003),
        ],
        8,
        0.51,
        1,
    )
    for k in range(6):
        orb(
            body,
            gold,
            s * (0.02 + 0.015 * k),
            1.319 + 0.006 * k,
            0.125 - 0.005 * k,
            0.003,
            0.008,
            0.003,
            1,
            7,
            0.48 * s,
        )
        orb(
            body,
            lightgold,
            s * (0.006 + 0.009 * k),
            1.404 - 0.005 * k,
            0.078 + 0.003 * k,
            0.003,
            0.006,
            0.002,
            1,
            6,
            0.41 * s,
        )
camellia(body, 0, 1.309, 0.138, 0.45)
jewel(body, 0, 1.357, 0.109, 0.61)
loft(
    body,
    "Night",
    [
        (0.957, 0.16, 0.115),
        (1.021, 0.15, 0.116),
        (1.111, 0.129, 0.098),
        (1.159, 0.144, 0.102),
    ],
    36,
)
for k in range(3):
    for h in range(3):
        path = []
        for j in range(121):
            a = j * TAU / 120
            t = h * TAU / 3 + 22 * a
            d = 0.008 * cos(t)
            path.append(
                (
                    (0.16 - 0.013 * k + d) * sin(a),
                    1.003 + k * 0.051 + 0.012 * sin(2 * a + 0.4 * k) + 0.008 * sin(t),
                    (0.13 - 0.009 * k + d) * cos(a),
                    0.0102,
                )
            )
        tube(body, [wine, "bc1027", "e02639"][h], path, 7, ref=(0, 1, 0))
for s in (-1, 1):
    path = [
        (s * 0.165, 1.047, 0.044),
        (s * 0.13, 0.996, 0.117),
        (s * 0.067, 0.969, 0.152),
        (0.026, 0.999, 0.152),
    ]
    tube(body, gold, [(x, y, z, 0.0023) for x, y, z in path], 6, tag=1)
    for j, p in enumerate(samples(path, 10)):
        orb(body, gold, *p, 0.0046, tag=1, n=6)
    jewel(body, s * 0.07, 0.962, 0.152, 0.42)
for j in range(8):
    a = TAU * j / 8
    L = 0.08 if j % 2 == 0 else 0.051
    tube(
        body,
        gold,
        [
            (0.028, 0.993, 0.157, 0.004),
            (0.028 + 0.029 * cos(a), 0.993 + 0.029 * sin(a), 0.158, 0.012),
            (0.028 + L * cos(a), 0.993 + L * sin(a), 0.16, 0.0002),
        ],
        7,
        0.5,
        1,
    )
tube(
    body,
    old,
    [
        (
            0.028 + 0.051 * cos(i * TAU / 44),
            0.993 + 0.051 * sin(i * TAU / 44),
            0.152,
            0.0036,
        )
        for i in range(45)
    ],
    6,
    tag=1,
)
jewel(body, 0.028, 0.994, 0.166, 0.83)
for j in (-1, 1):
    tube(
        body,
        red,
        [
            (-0.148, 1.011, 0.079, 0.008),
            (-0.21, 1.02 + j * 0.037, 0.114, 0.012),
            (-0.252, 0.987 + j * 0.059, 0.104, 0.009),
            (-0.197, 0.997, 0.101, 0.011),
            (-0.149, 1.012, 0.083, 0.013),
        ],
        10,
    )
camellia(body, -0.155, 1.014, 0.095, 0.54)
# Soft inner skirt with a continuous weighted hem and two layers of ruffles.
petals = []


def bell(v, u):
    t = TAU * u
    k = 0.004 + 0.025 * v * v
    d = 0.157 + 0.155 * (v**1.19) + k * cos(13 * t)
    return (
        d * sin(t),
        1.00
        - 0.262 * v
        + (0.023 * sin(7 * t) + 0.039 * cos(t + 0.8) + 0.031 * sin(t * 2)) * v**2,
        (d - 0.043) * cos(t),
    )


for j in range(10):
    petals.append(chain("Pleat%d." % j, root, lambda v: bell(v, j / 10), "skirt", 2))


def wrap(t, u):
    k = int(u * 10)
    w = u * 10 - k
    weights = {}
    for b, m in [(petals[k % 10], 1 - w), (petals[(k + 1) % 10], w)]:
        for name, a in b(t).items():
            weights[name] = a * m
    return weights


for k, c in enumerate([teal, gold, "Silk"]):

    def outer(v, u):
        x, y, z = bell(v, u)
        r = 1 + k * 0.022 * v
        return (r * x, y + [0, 0.029, 0.034][k] * v, z * r)

    grid(
        wrap,
        c,
        13,
        100,
        outer,
        (lambda v, u: atlas(0, v, abs(4 * u - 2 * int(2 * u) - 1)))
        if k == 2
        else int(k == 1),
        True,
        True,
    )
for j in range(8):
    s = -1 if j % 2 else 1
    theta = s * (0.649 + (j // 2) * 0.745)
    length = [0.287, 0.406, 0.639, 0.741][j // 2] + (0.021 if s > 0 else -0.019)

    def leaf(v, u):
        t = theta + (u - 0.5) * (0.82 - 0.18 * v * v) + s * 0.128 * sin(5 * v)
        d = (
            0.168
            + 0.162 * sin(v * 1.65)
            + length * 0.56 * v * v
            + 0.022 * v * cos(u * 3 * pi + v * 2)
            + 0.01 * sin(7 * pi * u + 2 * v) * v**2
        )
        return (
            d * sin(t),
            0.985 - length * v + 0.062 * v**3 * abs(2 * u - 1) + 0.025 * sin(9 * v) * v,
            d * (0.752 + 0.148 * v) * cos(t) - v * v * 0.11,
        )

    b = chain("Hem%d." % j, root, lambda t: leaf(t, 0.5), "coat", 4)
    grid(
        b,
        "Silk",
        21,
        19,
        leaf,
        lambda v, u: atlas([0, 0, 1, 2][j // 2], v, u),
        False,
        True,
    )
    for edge in (0, 1):
        tube(b, gold, [(*leaf(p / 23, edge), 0.0029) for p in range(24)], 6, 0.92, 1)
    tube(b(1), gold, [(*leaf(1, p / 19), 0.003) for p in range(20)], 6, 0.92, 1)
    jewel(b(0.97), *leaf(0.973, 0.5), 0.50)
for s in (-1, 1):
    run = (
        [
            (-0.153, 1.01, 0.091),
            (-0.297, 1.041, 0.075),
            (-0.421, 1.036, 0.063),
            (-0.572, 0.908, 0.058),
            (-0.682, 0.834, 0.116),
            (-0.854, 0.645, 0.084),
            (-0.717, 0.36, -0.16),
        ]
        if s == -1
        else [
            (0.14, 1.014, -0.009),
            (0.24, 0.915, -0.166),
            (0.287, 0.756, -0.255),
            (0.23, 0.651, -0.409),
            (0.246, 0.48, -0.5),
            (0.366, 0.37, -0.48),
        ]
    )
    b = chain("Bow%d." % s, root, lambda v: cat(run, v), "ribbon", 5)

    def braid(t, u):
        w = (0.027 + 0.012 * sin(9 * t)) * (1 - 0.42 * t) * cos(u * TAU)
        phi = 4 * t + 1.52 * sin(5 * t)
        x, y, z = cat(run, t)
        return (
            x + 0.53 * w * sin(phi),
            y + w * cos(phi),
            z + w * sin(phi) + 0.003 * sin(u * TAU),
        )

    grid(b, red, 48, 12, braid)
    for side in (0, 0.5):
        tube(b, gold, [(*braid(p / 42, side), 0.00184) for p in range(43)], 6, tag=1)
    jewel(b(1), *run[-1], 0.54)
    if s < 0:
        for k in (-1, 1):

            def tassel(t):
                return (
                    -0.177 - (0.195 + 0.043 * k) * t - 0.016 * sin(t * 7),
                    1.008 - (0.199 - k * 0.035) * t,
                    0.115 + 0.165 * t,
                )

            c = chain("Knot%s." % k, root, tassel, "ribbon", 4)
            tube(
                lambda t, u: c(0.65 * t),
                wine,
                [(*tassel(i / 20), 0.009) for i in range(14)],
                7,
            )
            for h in range(8):
                trail = []
                for step_id in range(11):
                    x, y, z = tassel(0.61 + 0.039 * step_id)
                    trail.append(
                        (
                            x + 0.019 * cos(h * 2.39) * step_id / 10,
                            y + 0.011 * sin(2 * h) * step_id / 10,
                            z + 0.016 * sin(h * 2.39) * step_id / 10,
                            0.006 * (1 - 0.9 * (step_id / 10) ** 5),
                        )
                    )
                tube(
                    lambda t, u: c(0.61 + 0.39 * t), [red, rose, wine][h % 3], trail, 6
                )
            orb(c(0.639), gold, *tassel(0.64), 0.015, tag=1, n=10)
            jewel(c(0.46), *tassel(0.46), 0.71)
    # Legs and boots
    x = s * 0.094
    thigh = joint("Thigh" + str(s), root, (x, 0.91, 0))
    shin = joint("Knee" + str(s), thigh, (x, 0.51, 0.016))
    foot = joint("Ankle" + str(s), shin, (x, 0.127, 0))
    loft(
        thigh,
        skin,
        [
            (0.94, 0.083, 0.086, x, 0),
            (0.865, 0.092, 0.1, x, 0),
            (0.72, 0.081, 0.087, x, 0.011),
            (0.602, 0.062, 0.066, x, 0.016),
        ],
        24,
        4,
    )

    # Single continuous weighted leg profile from thigh to ankle.
    def hose(v, u):
        k = smooth((v - 0.16) / 0.31)
        return {thigh: 1 - k, shin: k}

    loft(
        hose,
        navy,
        [
            (0.677, 0.078, 0.084, x, 0.013),
            (0.61, 0.067, 0.074, x, 0.012),
            (0.562, 0.056, 0.066, x, 0.012),
            (0.518, 0.056, 0.062, x, 0.017),
            (0.486, 0.053, 0.056, x, 0.009),
            (0.45, 0.053, 0.059, x, 0.001),
            (0.396, 0.054, 0.061, x, -0.011),
            (0.34, 0.05, 0.056, x, -0.007),
            (0.255, 0.039, 0.046, x, 0),
            (0.174, 0.033, 0.037, x, 0),
            (0.1, 0.032, 0.035, x, 0.002),
        ],
        30,
    )
    for h, c in [
        (0.676, gold),
        (0.666, ink),
        (0.649, gold),
        (0.76, ink),
        (0.768, gold),
    ]:
        band(
            thigh,
            c,
            h,
            0.091 if h > 0.7 else 0.079,
            0.095 if h > 0.7 else 0.085,
            0.021 if c == ink else 0.005,
            0.011,
            x,
        )
    jewel(thigh, x + s * 0.048, 0.752, 0.088, 0.58)
    tube(
        thigh,
        gold,
        [
            (x + s * 0.049, 0.754, 0.088, 0.003),
            (x + s * 0.035, 0.709, 0.09, 0.005),
            (x + s * 0.027, 0.677, 0.094, 0.003),
        ],
        6,
        tag=1,
    )
    for h in [0.286, 0.17, 0.15]:
        band(
            shin,
            gold,
            h,
            0.047 if h > 0.2 else 0.04,
            0.05 if h > 0.2 else 0.041,
            0.007,
            -0.004 if h > 0.2 else 0,
            x,
        )
    for m in (-1, 1):
        tube(
            shin,
            gold,
            [
                (x + 0.046 * m, 0.41, 0.026, 0.0005),
                (x + 0.023 * m, 0.366, 0.055, 0.006),
                (x + 0.017 * m, 0.316, 0.049, 0.004),
                (x + 0.033 * m, 0.258, 0.034, 0.006),
                (x, 0.196, 0.04, 0.004),
            ],
            7,
            tag=1,
        )
    jewel(shin, x, 0.264, 0.046, 0.66)
    for k in range(9):
        a = k / 8 * pi
        orb(
            shin,
            gold,
            x + s * 0.041 * cos(a),
            0.392 + 0.02 * sin(a),
            0.048 - 0.016 * abs(cos(a)),
            0.004,
            0.012,
            0.005,
            1,
            7,
            -s * a,
        )

    def shoe(t, u):
        z, h, w, d = cat(
            [
                (-0.061, 0.08, 0.004, 0.006),
                (-0.047, 0.087, 0.031, 0.039),
                (-0.02, 0.1, 0.043, 0.058),
                (0.017, 0.094, 0.042, 0.058),
                (0.05, 0.068, 0.041, 0.041),
                (0.106, 0.052, 0.048, 0.034),
                (0.154, 0.048, 0.041, 0.029),
                (0.191, 0.052, 0.007, 0.009),
            ],
            t,
        )
        return x + w * sin(TAU * u), h + d * cos(TAU * u), z

    grid(foot, ink, 48, 36, shoe)
    for side in [-1, 1]:
        for j in (0, 1):
            rail = [
                (
                    *shoe(
                        0.35 + i * 0.65 / 36,
                        0.5 + side * (0.065 + 0.05 * j + 0.038 * sin(i * 0.24)),
                    ),
                    0.0038 if j == 0 else 0.0028,
                )
                for i in range(37)
            ]
            tube(foot, gold, rail, 8, tag=1)
        tube(
            foot,
            lightgold,
            [
                (
                    *shoe(0.68 + 0.27 * i / 25, 0.5 + side * 0.22 * sin(pi * i / 25)),
                    0.0037,
                )
                for i in range(26)
            ],
            8,
            tag=1,
        )
    for k in range(3):
        px, py, pz = shoe(0.61 + 0.08 * k, 0.5)
        orb(foot, gold, px, py, pz, 0.012, 0.005, 0.014, 1)
        orb(foot, aqua, px, py - 0.004, pz, 0.007, 0.004, 0.009, 3)
    flower(foot, x + s * 0.04, 0.087, 0.017, 0.6)
    loft(
        foot,
        gold,
        [
            (0.003, 0.012, 0.012, x, -0.026),
            (0.039, 0.014, 0.017, x, -0.026),
            (0.074, 0.027, 0.03, x, -0.026),
        ],
        16,
        1,
    )
    for m in (-1, 1):
        tube(
            foot,
            gold,
            [
                (x + m * 0.034, 0.12, 0.016, 0.004),
                (x + m * 0.04, 0.069, 0.038, 0.004),
                (x + m * 0.044, 0.038, 0.117, 0.004),
                (x, 0.052, 0.192, 0.005),
            ],
            8,
            tag=1,
        )
        tube(
            foot,
            gold,
            [
                (x + m * 0.043, 0.04, 0.122, 0.004),
                (x + m * 0.022, 0.079, 0.098, 0.008),
                (x, 0.096, 0.066, 0.003),
            ],
            7,
            tag=1,
        )
    jewel(foot, x, 0.099, 0.067, 0.49)
    # arms, gathered sleeve cap, fitted undergloves and wide embroidered silk
    collar = joint("Clavicle" + str(s), body, (0.041 * s, 1.369, 0))
    arm = joint("Arm" + str(s), collar, (0.16 * s, 1.349, 0))
    low = joint("Elbow" + str(s), arm, (0.43 * s, 1.349, 0.015))
    hand = joint("Wrist" + str(s), low, (0.677 * s, 1.349, 0.023))

    def cuff(b, c, x0, x1, r0, r1, tag=0):
        tube(
            b,
            c,
            [(x0 * s, 1.349, 0.013, r0), (x1 * s, 1.349, 0.013, r1)],
            22,
            0.95,
            tag,
        )

    # Continuously weighted sleeve from shoulder cap to forearm.
    def armShape(v, u):
        x = 0.117 + 0.554 * v
        w = splined(
            [
                (0.117, 0.043),
                (0.145, 0.054),
                (0.169, 0.0565),
                (0.213, 0.056),
                (0.264, 0.053),
                (0.348, 0.048),
                (0.414, 0.046),
                (0.45, 0.045),
                (0.51, 0.04),
                (0.56, 0.033),
                (0.613, 0.028),
                (0.671, 0.022),
            ],
            x,
        )[0]
        return (s * x, 1.349 + w * cos(TAU * u), 0.013 + 0.005 * v + w * sin(TAU * u))

    def armBlend(v, u):
        elbow = smooth((v - 0.435) / 0.23)
        upper = smooth(v / 0.178)
        cap = 0.78 * (1 - upper) * smooth(v / 0.066)
        return {
            body: 1 - upper - cap,
            collar: cap,
            arm: upper * (1 - elbow),
            low: elbow,
        }

    grid(armBlend, skin, 52, 32, armShape, 4, True, s < 0)

    # Embroidered loops from the collar, over the clavicle and under the clasp.
    def bridge(v, u):
        start = smooth(v / 0.61)
        end = smooth((v - 0.38) / 0.61)
        return {body: 1 - start, collar: start - end, arm: end}

    for j in (0, 1):
        rows = [
            (0.060 * s, 1.402, 0.041, 0.008),
            (0.107 * s, 1.374 + 0.031 * j, 0.068, 0.010),
            (0.142 * s, 1.363 + 0.036 * j, 0.078 - 0.01 * j, 0.012),
            (0.182 * s, 1.379 + 0.031 * j, 0.076 - 0.024 * j, 0.012),
            (0.217 * s, 1.379 + 0.028 * j, 0.063 - 0.031 * j, 0.010),
            (0.237 * s, 1.361 + 0.022 * j, 0.052 - 0.018 * j, 0.006),
        ]
        tube(bridge, navy, rows, 12, 0.56)
        tube(
            bridge,
            gold,
            [(x, y - 0.009, z + 0.006, 0.00175) for x, y, z, r in rows],
            8,
            0.73,
            1,
        )
    flower(arm, s * 0.211, 1.375, 0.087, 0.36)
    jewel(body, 0.131 * s, 1.369, 0.087, 0.42)
    cuff(arm, deep, 0.206, 0.263, 0.076, 0.069)
    for k in (0.206, 0.221, 0.26):
        cuff(
            arm,
            gold,
            k,
            k + 0.006,
            0.077 if k < 0.24 else 0.075,
            0.077 if k < 0.24 else 0.07,
            1,
        )
    jewel(arm, s * 0.231, 1.346, 0.09, 0.72)
    # lacquer vambrace, trim and tiny pearl beads
    cuff(low, deep, 0.546, 0.681, 0.048, 0.032)
    for k in (0.553, 0.576, 0.653, 0.67):
        cuff(
            low,
            gold,
            k,
            k + 0.005,
            0.05 if k < 0.65 else 0.036,
            0.05 if k < 0.65 else 0.036,
            1,
        )
    for k in range(7):
        orb(
            low,
            lightgold,
            s * (0.583 + 0.009 * k),
            1.368,
            0.049 - 0.0017 * k,
            0.0032,
            tag=1,
            n=7,
        )
    jewel(low, 0.625 * s, 1.348, 0.051, 0.38)

    # Model on the bias. The cuff stays on the arm while the trailing edge
    # turns onto its own plane with three independently driven longitudinal rails.
    def sleev(v, u):
        t = TAU * (u + 0.5)
        fullness = (0.5 - 0.5 * cos(t)) ** 1.15
        tail = fullness * v**1.32
        edge = smooth((v - 0.47) / 0.53)
        scallop = cos(6 * t + 0.8 * sin(5 * v))
        dx = 0.233 + 0.223 * v + (0.30 if s > 0 else 0.45) * tail
        dx += (
            edge * (0.052 * cos(4 * t) + 0.02 * scallop)
            + 0.058 * sin(10 * v + t) * tail
        )
        dy = (0.076 + 0.066 * v) * cos(t) - tail * (
            (0.535 if s > 0 else 0.49) + 0.078 * sin(2 * t + 5 * v)
        )
        dz = (0.078 + 0.103 * v) * sin(t)
        # Folds broaden away from the arm and run into the wavy selvedge.
        dy += v * (
            0.024 * sin(5 * t + 5 * v) + 0.012 * sin(9 * t - 3 * v)
        ) + tail * 0.106 * sin(v * 10 - 0.5)
        dz += v * (
            0.027 * sin(4 * t - 4 * v) + 0.008 * sin(11 * t - 4 * v)
        ) + tail * 0.083 * sin(13 * v + 2 * t)
        turn = (1.09 if s > 0 else -0.39) * v**1.45 * fullness
        y = dy * cos(turn) - dz * sin(turn)
        z = dy * sin(turn) + dz * cos(turn)
        return (s * dx, 1.35 + y, 0.011 + z)

    stations = (0, 0.184, -0.184)
    rails = [
        chain(prefix + "%d." % s, arm, lambda t: sleev(t, offset), "sleeve", 6)
        for prefix, offset in zip(("Sleeve", "SleeveBack", "SleeveFront"), stations)
    ]

    def drape(v, u):
        omega = (u + 0.5) % 1 - 0.5
        edge = abs(omega)
        mid, side = rails[0], rails[1 if omega > 0 else 2]
        if edge < 0.184:
            blend = smooth(edge / 0.184)
            return {
                **{n: (1 - blend) * w for n, w in mid(v).items()},
                **{n: blend * w for n, w in side(v).items()},
            }
        blend = smooth((edge - 0.184) / 0.265)
        return {**{n: (1 - blend) * w for n, w in side(v).items()}, arm: blend}

    for a, d, k in [(0, 0.748, 0), (0.748, 0.921, 2), (0.921, 1, 1)]:

        def ss(v):
            return lerp(a, d, v)

        grid(
            lambda v, u: drape(ss(v), u),
            "Silk",
            25 if not a else 9,
            96,
            lambda v, u: sleev(ss(v), u),
            lambda v, u: atlas(k, v if not a else 0.28 + 0.64 * v, abs(2 * u - 1)),
            False,
            s < 0,
        )
    for a in (0.046, 0.748, 0.917, 0.987):

        def trim(v, u):
            x, y, z = sleev(a + v * 0.011, u)
            return (
                x + 0.001 * s,
                y + 0.001 * cos(TAU * u + pi),
                z + 0.001 * sin(TAU * u + pi),
            )

        grid(lambda v, u: drape(a + v * 0.011, u), gold, 2, 72, trim, 1, False, s < 0)

    # Palm taper and thenar pad, MCP/PIP/DIP on all four fingers, CMC/MCP/IP on each thumb.
    def palm(v, u):
        x, y, w, d, z = cat(
            [
                (0.661, 1.349, 0.017, 0.014, 0.022),
                (0.679, 1.349, 0.024, 0.017, 0.023),
                (0.703, 1.35, 0.034, 0.020, 0.025),
                (0.721, 1.351, 0.04, 0.0189, 0.026),
                (0.747, 1.351, 0.041, 0.013, 0.025),
                (0.758, 1.353, 0.032, 0.011, 0.026),
                (0.764, 1.358, 0.002, 0.003, 0.027),
            ],
            v,
        )
        edge = cos(TAU * u)
        inside = sin(TAU * u)
        if s > 0:
            mound = exp(-(((x - 0.71) / 0.022) ** 2)) * max(0, edge + 0.21) ** 1.7
            y += 0.003 * mound
            z += 0.007 * mound * max(0, inside + 0.27)
            x -= smooth((x - 0.724) / 0.038) * (
                0.014 * max(0, -edge) ** 2 + 0.002 * edge**2
            )
        return (x * s, y + w * edge, z + d * inside)

    grid(hand, skin, 34, 40, palm, 4, True, s < 0)
    orb(hand, skin, 0.705 * s, 1.364, 0.03, 0.024, 0.019, 0.012, 4, 24, 0.44 * s)
    for k in (-1, 1):
        tube(
            hand,
            "f3ae93",
            [
                (s * 0.701, 1.358 + k * 0.006, 0.043, 0.00004),
                (s * 0.714, 1.346 + k * 0.005, 0.0446, 0.00036),
                (s * 0.728, 1.341 + k * 0.005, 0.044, 0.0001),
            ],
            6,
            0.67,
            2,
        )
    for k in range(4):
        length = [0.079, 0.088, 0.081, 0.064 if s > 0 else 0.072][k]
        y = 1.381 - 0.0198 * k
        start = 0.75 - [0.001, 0, 0.002, 0.009 if s > 0 else 0.004][k]
        joints = []
        prefix = "Finger%s.%d" % (s, k)
        for i, h in enumerate([0, 0.44, 0.742]):
            n = prefix + ["", ".PIP", ".DIP"][i]
            joints.append(
                joint(
                    n,
                    hand if i == 0 else joints[-1],
                    ((start + length * h) * s, y, 0.026),
                )
            )

        def fingerWeight(v, u):
            a = smooth((v - 0.372) / 0.25)
            d = smooth((v - 0.66) / 0.24)
            m = smooth(v / 0.22)
            return {hand: 1 - m, joints[0]: m - a, joints[1]: a - d, joints[2]: d}

        def digit(v, u):
            r = splined(
                [
                    (0, 0.0123),
                    (0.158, 0.0112),
                    (0.31, 0.0091),
                    (0.46, 0.0091),
                    (0.532, 0.0093),
                    (0.643, 0.0086),
                    (0.75, 0.00845),
                    (0.861, 0.00787),
                    (0.925, 0.00745),
                    (0.954, 0.00674),
                    (0.981, 0.0045),
                    (0.993, 0.0026),
                    (1, 0.00034),
                ],
                v,
            )[0] * (1 - 0.052 * k)
            return (
                (start + length * (v * 1.16 - 0.16)) * s,
                y + r * cos(TAU * u),
                0.026 + r * 0.94 * sin(TAU * u),
            )

        grid(fingerWeight, skin, 52, 20, digit, 4, True, s < 0)
        orb(
            joints[2],
            "ffc8ba",
            s * (start + 0.854 * length),
            y,
            0.0196,
            0.008,
            0.005,
            0.0016,
            4,
            9,
        )
    thumb = [
        (0.698 * s, 1.362 if s > 0 else 1.366, 0.030 if s > 0 else 0.037),
        (0.715 * s, 1.383 if s > 0 else 1.385, 0.042 if s > 0 else 0.045),
        ((0.733 if s > 0 else 0.736) * s, 1.401, 0.052),
        ((0.75 if s > 0 else 0.756) * s, 1.412, 0.055),
    ]
    joints = []
    for j in range(3):
        joints.append(
            joint("Thumb%d.%d" % (s, j), hand if not j else joints[-1], thumb[j])
        )

    def thumbSkin(v, u):
        k = smooth((v - 0.22) / 0.21)
        d = smooth((v - 0.57) / 0.21)
        return {joints[0]: 1 - k, joints[1]: k - d, joints[2]: d}

    tube(
        thumbSkin,
        skin,
        [
            (
                *cat(thumb, t / 52),
                splined(
                    [
                        (0, 0.019),
                        (0.29, 0.0154 if s > 0 else 0.0136),
                        (0.68, 0.01045),
                        (0.87, 0.0093),
                        (0.94, 0.0074),
                        (0.978, 0.0048),
                        (0.992, 0.0026),
                        (1, 0.0003),
                    ],
                    t / 52,
                )[0],
            )
            for t in range(53)
        ],
        13,
        1,
        4,
    )
# Celestial folding fan. Sixteen independent ribs open about a common pin.
fan = joint("Solstice", "Wrist-1", (-0.765, 1.414, 0.056))
# The lower handle stays in the grip. The hinged leaves can rotate independently above the palm.
line("Wrist-1", old, (-0.762, 1.272, 0.051), (-0.765, 1.414, 0.056), 0.008)
line("Wrist-1", gold, (-0.762, 1.272, 0.051), (-0.763, 1.304, 0.052), 0.0085)
orb("Wrist-1", gold, -0.762, 1.272, 0.051, 0.0086, tag=1, n=10)
line(fan, gold, (-0.765, 1.414, 0.056), (-0.765, 1.49, 0.056), 0.009)
jewel(fan, -0.765, 1.419, 0.066, 0.69)
for j in range(16):
    b = joint("Rib%02d" % j, fan, (-0.765, 1.415, 0.056))

    def panel(t, u):
        a = (u - 0.5) * 0.164
        radius = 0.078 + t * 0.329
        return (
            -0.765 + radius * sin(a),
            1.415 + radius * cos(a),
            0.056 + 0.0065 * abs(2 * u - 1) + j * 0.00023,
        )

    def dye(i, k):
        if i in [1, 3, 12, 15, 18]:
            return gold
        if i >= 15:
            return deep
        if i >= 12:
            return teal
        if i < 6:
            return blue
        if i == 9 + (j % 4):
            return aqua
        if i in (8, 9) and j % 2 == 1:
            return gold
        return ivory

    grid(b, "Silk", 18, 4, panel, lambda v, u: atlas(2, 1 - v, (j + 1 - u) / 16), False)
    line(b, gold, (-0.765, 1.415, 0.063), (-0.765, 1.824, 0.063), 0.0026)
    orb(b, lightgold, -0.765, 1.809, 0.065, 0.006, 0.017, 0.004, 1, 6)
    orb(b, mint, -0.765, 1.701, 0.066, 0.008, 0.016, 0.005, 3, 7)
    for s in (-1, 1):
        tube(
            b,
            gold,
            [
                (-0.765, 1.676, 0.067, 0.001),
                (-0.765 + s * 0.014, 1.687, 0.068, 0.003),
                (-0.765 + s * 0.016, 1.711, 0.068, 0.0016),
                (-0.765, 1.727, 0.067, 0.0007),
            ],
            5,
            tag=1,
        )
        tube(
            b,
            teal,
            [
                (-0.765, 1.765, 0.068, 0.001),
                (-0.765 + s * 0.014, 1.776, 0.059, 0.004),
                (-0.765 + s * 0.021, 1.789, 0.07, 0.0001),
            ],
            5,
            tag=1,
        )


# Shape in bind space. Apply the same map to vertices and edit-bone pivots.
# Rearrange facial landmarks, rescale the skull, and lengthen femur and tibia.
def descends(n, root_name):
    while n:
        if n == root_name:
            return True
        n = bone[n][0]
    return False


def shape(v, n):
    x, y, z = v
    if descends(n, head):
        # Keep the arc lengths of the streaming lengths; scale the hairline with the skull.
        tail = n.startswith(("Silk", "Wave", "Thread"))
        factor = smooth((abs(x) - 0.075) / 0.39) if tail else 0
        scale = 0.884 + 0.093 * factor
        if n.startswith(("Earring", "Wisp")):
            scale = 0.84
        dy = 0.005 * smooth((y - 1.592) / 0.083)
        if n in ("Head", "Jaw", "Smile") or n.startswith(
            ("Lid", "Cheek", "Under", "Brow", "Eye")
        ):
            dy += (
                -0.002
                + 0.006 * smooth((y - 1.481) / 0.032)
                - 0.002 * smooth((y - 1.529) / 0.043)
                - 0.002 * smooth((y - 1.612) / 0.07)
            )
            if y < 1.48:
                dy *= smooth((y - 1.476) / 0.004)
        if n == "Head" and y == 1.476:
            dy = 0
        return V(
            (
                x * scale,
                1.467 + (y - 1.476 + dy) * (0.875 + 0.016 * factor) - 0.121 * factor,
                z * scale,
            )
        )
    if n.startswith(("Thigh", "Knee", "Ankle")):
        return V((x * 1.044, 0.91 + (y - 0.91) * 1.079, z * 1.025))
    if n.startswith(("Finger", "Thumb", "Wrist", "Rib", "Solstice")):
        s = 1 if x > 0 else -1
        a = 1.424 if x > 0 else 1.015
        return V(
            (
                s * 0.708 + (x - s * 0.677) * a,
                1.349 + (y - 1.349) * a,
                0.023 + (z - 0.023) * a,
            )
        )
    if n.startswith(("Arm", "Elbow", "Clavicle", "Sleeve")):
        return V((x * 1.046, 1.349 + (y - 1.349) * 0.985, z * 0.98))
    if n.startswith(("Hem", "Pleat", "Knot", "Bow")):
        return V((x, y, z))
    narrow = exp(-(((y - 1.124) / 0.102) ** 2))
    nx = x * (
        1.0
        - 0.078 * narrow
        + 0.014 * smooth((y - 1.2) / 0.16)
        - 0.222 * smooth((y - 1.39) / 0.058)
    )
    rounding = exp(
        -(((y - 1.257) / 0.064) ** 2) - ((abs(x) - 0.074) / 0.061) ** 2
    ) * smooth((z - 0.02) / 0.074)
    return V(
        (
            nx,
            y,
            z * (1.0 - 0.049 * narrow - 0.128 * smooth((y - 1.394) / 0.05))
            + 0.033 * rounding,
        )
    )


for i, w in enumerate(weights):
    x, depth, y = pts[i]
    p = V((x, y, -depth))
    v = (
        shape(p, w)
        if isinstance(w, str)
        else sum((shape(p, k) * v for k, v in w.items()), V())
        / max(1e-6, sum(w.values()))
    )
    pts[i] = cv(v)
for name, (p, v) in list(bone.items()):
    bone[name] = (p, shape(v, name))

# Native Blender armature with real pose channels and linear skinning
armData = bpy.data.armatures.new("Wind and tide")
rig = bpy.data.objects.new("Haryeon", armData)
sc.collection.objects.link(rig)
ctx = bpy.context
ctx.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
for n, (parent, p) in bone.items():
    eb = armData.edit_bones.new(n)
    eb.head = cv(p)
    eb.tail = eb.head + V((0, 0, 0.072))
    if parent:
        eb.parent = armData.edit_bones[parent]
bpy.ops.object.mode_set(mode="OBJECT")
mesh = bpy.data.meshes.new("Tide dancer")
mesh.from_pydata(pts, [], faces)
mesh.update()
char = bpy.data.objects.new("Haryeon_Silk", mesh)
sc.collection.objects.link(char)
char.parent = rig
for name in bone:
    char.vertex_groups.new(name=name)
groups = {}
for i, w in enumerate(weights):
    if isinstance(w, str):
        w = {w: 1.0}
    for n, v in w.items():
        if v > 0.00001:
            groups.setdefault((n, round(v, 5)), []).append(i)
for (n, v), ids in groups.items():
    char.vertex_groups[n].add(ids, v, "REPLACE")
mod = char.modifiers.new("Tide dancer", "ARMATURE")
mod.object = rig
mats = {}
for c in dict.fromkeys(colors):
    mat = bpy.data.materials.new("H_" + c)
    if c in ("Silk", "Portrait"):
        asset = "portrait.png" if c == "Portrait" else "silk.png"
        mat.use_nodes = True
        graph = mat.node_tree
        bsdf = graph.nodes.get("Principled BSDF")
        tex = graph.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(A / asset))
        tex.image.pack()
        tex.image.filepath = "//assets/" + asset
        graph.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.39 if c == "Silk" else 0.59
    else:
        mat.diffuse_color = [
            (int(c[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)
        ] + [1]
        mat.metallic = 0.63 if c in (gold, lightgold) else 0
        mat.roughness = 0.29
    mats[c] = len(mesh.materials)
    mesh.materials.append(mat)
for p, c in zip(mesh.polygons, colors):
    p.material_index = mats[c]
    p.use_smooth = True
uv = mesh.uv_layers.new(name="Haeon")
for corner in mesh.loops:
    uv.data[corner.index].uv = params[corner.vertex_index]


def ease(a, b, t):
    v = min(1, max(0, (t - a) / (b - a)))
    return v * v * (3 - 2 * v)


from motion import key, write_camera  # noqa: E402

C = Quaternion((1, 0, 0), pi / 2)
rest = armData.bones[root].matrix_local.to_quaternion()
T = rest.inverted() @ C
prev = {}
angles = {}

local = {}


def rot(x, y, z):
    return Euler(tuple(map(rad, (x, y, z))), "XYZ").to_quaternion()


@lru_cache(None)
def world(n):
    if not n:
        return Quaternion(), V()
    parent, p = bone[n]
    q, pos = world(parent)
    angle, move = local[n]
    return q @ angle, pos + q @ (p + move - angle @ p)


def xyz(n, p):
    q, x = world(n)
    return x + q @ V(p)


def pose(n, x=0, y=0, z=0, move=None, scale=None, rotation=None):
    p = rig.pose.bones[n]
    angle = rotation if rotation is not None else rot(x, y, z)
    local[n] = (angle, V(move) if move is not None else V())
    q = T @ angle @ T.inverted()
    if n in prev and q.dot(prev[n]) < 0:
        q.negate()
    prev[n] = q
    angles.setdefault(n, []).append((frame, q))
    if move is not None:
        p.location = T @ (V(move) * (0.803 if descends(n, head) else 1))
        p.keyframe_insert("location", frame=frame)
    if scale is not None:
        p.scale = (scale, 1, 1) if n.startswith("Rib") else (1, scale, 1)
        p.keyframe_insert("scale", frame=frame)


def reach(s, wrist, pole, orientation):
    """Two segment arm, in chest space. Pole is a direction, never an absolute elbow target."""
    sh = str(s)
    collar, upper, fore, palm = [
        "Clavicle" + sh,
        "Arm" + sh,
        "Elbow" + sh,
        "Wrist" + sh,
    ]
    cq = local[collar][0]
    c, a, b, h = [bone[n][1] for n in [collar, upper, fore, palm]]
    shoulder = c + cq @ (a - c)
    l1 = (b - a).length
    l2 = (h - b).length
    target = (
        V((wrist[0] * 1.036, 1.349 + (wrist[1] - 1.349) * 1.03, wrist[2] * 1.065))
        - shoulder
    )
    # Soften the approach to full extension. A hard reach limit introduces
    # an angular jerk when the law-of-cosines solution straightens.
    limit = l1 + l2 - 0.002
    soft = 0.064 if s > 0 else 0.024
    dist = max(0.08, target.length)
    if dist > limit - soft:
        dist = limit - soft * exp(-(dist - limit + soft) / soft)
    towards = target.normalized()
    bend = (V(pole) - towards * towards.dot(V(pole))).normalized()
    along = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    elbow = towards * along + bend * sqrt(max(0, l1 * l1 - along * along))
    forearm = towards * dist - elbow
    qa = (b - a).rotation_difference(elbow)
    qb = (h - b).rotation_difference(forearm)
    # Forearm pronation follows the wrist so the cuff doesn't twist independently.
    residual = qb.inverted() @ orientation
    twist = Quaternion((residual.w, residual.x, 0, 0)).normalized()
    if twist.w < 0:
        twist.negate()
    qb = qb @ Quaternion().slerp(twist, 0.57)
    pose(upper, rotation=cq.inverted() @ qa)
    pose(fore, rotation=qa.inverted() @ qb)
    pose(palm, rotation=qb.inverted() @ orientation)


def block(t):
    # Lower the centre of mass before the turn. Pelvis, shoulders, head and
    # hand finish the movement on different beats. The spell suspends the jump.
    pitch, yaw, roll, lift = key(
        t,
        [
            (0, 4, -166, 11, 0.25),
            (5.08, 4, -166, 11, 0.25),
            (5.59, 7, -139, 12, 0.209),
            (6.21, 1, -69, 3, 0.101),
            (6.76, -3, -17, -3, 0.007),
            (7.14, 3.6, 6, -5, -0.014),
            (7.72, 1, 12, -1, 0.009),
            (8.32, -2, 16, 2.5, 0.028),
            (8.81, -4, 24, -5.5, 0.047),
            (9.105, 1, 15, -2, 0.007),
            (9.315, 5, -7, 5, -0.051),
            (9.60, 3, -86, 1, 0.038),
            (9.93, -3, -204, -7, 0.149),
            (10.21, -7, -300, -11, 0.192),
            (10.46, -8, -361, -14, 0.163),
            (10.64, -5.5, -374, -11, 0.106),
            (10.89, -2, -355, -16, 0.059),
            (11.245, -6, -324, -26, 0.088),
            (11.47, -6, -321.8, -27.2, 0.095),
            (11.83, -4.7, -323, -24.5, 0.071),
            (12.42, -3, -337, -7, 0.077),
            (13.3, 0, -360, 0, 0.015),
        ],
    )
    accent = ease(10.43, 11.33, t) - ease(11.99, 13.2, t)
    drift, depth = key(
        t,
        [
            (0, 0, 0),
            (5.3, 0.052, -0.12),
            (6.18, -0.032, -0.034),
            (6.98, -0.012, 0.008),
            (7.55, 0.009, 0.004),
            (8.45, -0.013, -0.022),
            (9.14, -0.03, 0.012),
            (9.47, -0.071, 0.044),
            (9.955, -0.012, 0.061),
            (10.41, 0.068, 0.02),
            (10.78, 0.052, -0.039),
            (11.14, -0.02, -0.013),
            (11.48, -0.048, 0.002),
            (11.88, -0.037, 0.017),
            (12.49, 0.017, 0.051),
            (13.4, 0, 0),
        ],
    )
    pose(root, pitch, yaw, roll, move=(drift, lift, depth))
    inhale = (
        exp(-(((t - 7.51) / 0.323) ** 2))
        - 0.67 * exp(-(((t - 8.27) / 0.39) ** 2))
        + 0.66 * exp(-(((t - 10.851) / 0.29) ** 2))
        - 0.44 * exp(-(((t - 11.52) / 0.3) ** 2))
    )
    lean, turn, tilt = key(
        t,
        [
            (0, 1, -16, -7),
            (5.6, 2, -21, -8),
            (6.33, -2, 2, 1),
            (6.87, 2, 11, 3),
            (7.42, -2, 1, -5.6),
            (8.485, -5, -7, -3),
            (8.98, 0, 11, 3),
            (9.235, 7, 21, 9),
            (9.57, 4, 4, 7),
            (9.954, -6, -11, 1),
            (10.305, -9, -13, -5),
            (10.566, -10, -5, -2),
            (10.883, 4, -13, 1),
            (11.145, 2, -10, 5),
            (11.39, -1.55, -6.1, 12.6),
            (11.61, -0.7, -7.3, 11.5),
            (11.89, -1.9, -9, 13.6),
            (12.43, -2, -19, 14),
            (13.3, -2, 1, 0),
        ],
    )
    pose(
        body,
        lean - inhale * 1.4,
        turn,
        tilt,
        move=(0, 0.0058 * inhale, 0.0028 * inhale),
    )
    # Spot the viewer, look into the turn, then reacquire the viewer before the arm arrives.
    x, y, z = key(
        t,
        [
            (0, 8, -25, 8),
            (5.7, 6, -4, -1),
            (6.33, 9, 16, -3),
            (6.805, 13, 4, 6),
            (7.235, 10, -11, 14),
            (7.57, 3, -13, 11),
            (7.974, -6, -23, 5),
            (8.345, -3.4, -19, 2.1),
            (8.8, 1, -14, 7),
            (9.14, 6, -22, 5),
            (9.38, 8, -33, 3),
            (9.774, -1, -26, 1),
            (10.165, -4, 18, 7),
            (10.46, 1, 25, 9),
            (10.728, 6, 17, 1),
            (10.901, 10, 7, -4),
            (11.105, 0, -27, 6),
            (11.316, -17.5, -49, 23.2),
            (11.437, -19.3, -51.4, 25.4),
            (11.65, -16.35, -50, 24.3),
            (11.847, -14, -48, 25.7),
            (12.33, 3, -15, 5),
            (13.4, 0, 0, 1),
        ],
    )
    pose(throat, 0.36 * x, 0.39 * y, 0.32 * z)
    pose(head, 0.64 * x, 0.61 * y, 0.68 * z)
    smile, raiseBrow = key(
        t,
        [
            (0, 0.04, 0.0001),
            (7.16, 0.064, -0.0025),
            (7.475, 0.149, 0.0033),
            (7.75, 0.295, 0.0029),
            (8.116, 0.823, 0.0048),
            (8.35, 0.7, 0.0035),
            (8.84, 0.26, 0.001),
            (9.35, 0.068, -0.0022),
            (10.18, 0.13, 0.0002),
            (10.835, 0.28, 0.001),
            (11.056, 0.49, 0.0037),
            (11.35, 0.927, 0.0046),
            (11.5, 0.981, 0.0039),
            (11.8, 0.865, 0.0025),
            (12.52, 0.38, 0.002),
            (13.43, 0.19, 0),
        ],
    )
    gazeX, gazeY = key(
        t,
        [
            (0, -0.002, -0.002),
            (7.47, -0.0026, -0.0016),
            (7.666, -0.0018, 0.0005),
            (7.735, 0.00085, 0.0011),
            (8.213, 0.0006, 0.0009),
            (8.36, -0.0025, 0.0015),
            (8.68, -0.0023, 0.0013),
            (8.797, -0.0006, -0.0004),
            (9.481, -0.0016, -0.0012),
            (10.21, 0.0017, 0.0006),
            (10.669, 0.0019, -0.0008),
            (10.83, -0.0016, -0.0015),
            (11.015, -0.0018, -0.001),
            (11.137, 0.0015, 0.0004),
            (11.47, 0.00065, -0.0007),
            (11.76, 0.00048, -0.00057),
            (12.19, 0.00094, -0.0001),
            (13.4, 0, 0),
        ],
    )
    jaw = (
        smile
        - 0.065 * exp(-(((t - 11.157) / 0.123) ** 2))
        + 0.032 * exp(-(((t - 11.582) / 0.105) ** 2))
    )
    pose("Jaw", move=(0, -0.005 * jaw, 0.002 * jaw))
    pose("Smile", move=(0, -0.0305 * jaw, -0.0026 * max(0, jaw) ** 1.87))
    for s in (-1, 1):
        sh = str(s)
        liftCheek = exp(-(((t - 7.92 - 0.04 * s) / 0.25) ** 2)) + exp(
            -(((t - 11.24 + 0.045 * s) / 0.302) ** 2)
        )
        pose(
            "Cheek" + sh,
            move=(
                s * (smile * 0.001 + 0.0007 * liftCheek),
                smile * -0.0076 - 0.00054 * s + 0.00081 * liftCheek,
                0.001,
            ),
        )
        blink = 1 - ease(7.316, 7.638, t + 0.009 * s)
        for stamp, down, hold, up, amount in [
            (8.691, 0.078, 0.022, 0.142, 1),
            (9.912, 0.088, 0.045, 0.127, 0.95),
            (10.966, 0.075, 0.025, 0.147, 1),
        ]:
            bt = t + 0.004 * s
            blink += (
                amount
                * ease(stamp - down, stamp, bt)
                * (1 - ease(stamp + hold, stamp + hold + up, bt))
            )
        pose(
            "Brow" + sh,
            0,
            0,
            s * raiseBrow * 547,
            move=(0, raiseBrow + 0.00095 * s * liftCheek, 0),
        )
        pose("Eye" + sh, move=(gazeX, gazeY, 0))
        pose("Lid" + sh, move=(0, -0.0359 * blink, 0.0125 * blink))
        pose(
            "Under" + sh,
            move=(0, 0.0134 * blink + 0.00155 * smile * (1 - blink), 0.0091 * blink),
        )
        rise = exp(-(((t - 7.271) / 0.54) ** 2))
        sweep = exp(-(((t - 9.54) / 0.56) ** 2))
        if s < 0:
            wing = exp(-(((t - 8.64) / 0.395) ** 2)) + 0.83 * exp(
                -(((t - 10.585) / 0.335) ** 2)
            )
            pose(
                "Clavicle-1",
                2 * wing,
                4 + 9 * rise - 6 * wing,
                3 - 10 * accent - 8 * rise - 5 * wing - 1.8 * inhale,
            )
            wrist = key(
                t,
                [
                    (0, -0.563, 1.474, 0.244),
                    (5.72, -0.36, 1.642, 0.254),
                    (6.44, -0.343, 1.306, 0.362),
                    (6.88, -0.161, 1.218, 0.317),
                    (7.165, -0.126, 1.214, 0.347),
                    (7.45, -0.196, 1.255, 0.363),
                    (7.883, -0.515, 1.398, 0.276),
                    (8.37, -0.612, 1.547, 0.119),
                    (8.793, -0.553, 1.632, 0.022),
                    (9.355, -0.475, 1.386, 0.25),
                    (9.92, -0.243, 1.241, 0.324),
                    (10.34, -0.362, 1.463, 0.337),
                    (10.689, -0.577, 1.618, 0.112),
                    (10.989, -0.586, 1.53, -0.149),
                    (11.363, -0.486, 1.331, -0.356),
                    (11.601, -0.511, 1.345, -0.34),
                    (11.835, -0.51, 1.368, -0.321),
                    (12.54, -0.538, 1.582, -0.087),
                    (13.5, -0.533, 1.298, 0.243),
                ],
            )
            angle = key(
                t,
                [
                    (0, -8, 12, -8),
                    (6.74, 5, 5, 26),
                    (7.33, -6, 0, 17),
                    (7.48, -9, -4, 18),
                    (7.832, 1, -6, -12),
                    (8.05, -3, -9, -25),
                    (8.51, 5, -8, -4),
                    (8.93, -13, -5, 19),
                    (9.37, 1, 12, 12),
                    (10.09, -6, 9, 11),
                    (10.55, 3, -4, -35),
                    (11.13, -11, 7, -32),
                    (11.411, -5, 2, -42),
                    (11.83, -2, 0, -36),
                    (12.43, 6, 6, -32),
                    (13.57, 0, 0, 13),
                ],
            )
            reach(s, wrist, (-0.65, -1, -0.27), rot(*angle))
        else:
            offer = exp(-(((t - 11.23) / 0.222) ** 2))
            pose(
                "Clavicle1",
                -3.5 * offer,
                -4 - 8 * accent - 6 * sweep - 3.9 * offer,
                3 + 3 * accent + 1.8 * inhale + 2.5 * offer,
            )
            wrist = key(
                t,
                [
                    (0, 0.402, 0.949, 0.068),
                    (6.54, 0.426, 1.041, 0.231),
                    (7.56, 0.431, 1.015, 0.192),
                    (8.29, 0.604, 1.19, 0.167),
                    (8.764, 0.596, 1.417, 0.122),
                    (9.151, 0.419, 1.367, 0.288),
                    (9.623, 0.172, 1.204, 0.269),
                    (10.055, 0.367, 1.109, 0.301),
                    (10.538, 0.583, 1.343, 0.124),
                    (10.866, 0.439, 1.196, 0.284),
                    (11.085, 0.29, 1.186, 0.397),
                    (11.398, 0.114, 1.255, 0.565),
                    (11.589, 0.101, 1.276, 0.579),
                    (11.826, 0.134, 1.266, 0.545),
                    (12.27, 0.393, 1.319, 0.419),
                    (13.48, 0.482, 1.134, 0.25),
                ],
            )
            angle = key(
                t,
                [
                    (0, -16, -13, -54),
                    (6.93, -11, -48, -55),
                    (7.79, -23, -33, -32),
                    (8.47, -41, -19, -11),
                    (8.87, -36, -14, 11),
                    (9.41, -9, -78, -26),
                    (10.25, -32, -43, -41),
                    (10.6, -29, -24, -24),
                    (10.974, -54, -59, -38),
                    (11.161, -40, -63, -45),
                    (11.456, 1, -32, -40),
                    (11.616, 3, -30, -37),
                    (11.87, -2, -33, -39),
                    (12.24, -37, -53, -38),
                    (13.44, -26, -24, -22),
                ],
            )
            reach(s, wrist, (0.86, -1, -0.32), rot(*angle))
        for j in range(4):
            id = "Finger%s.%d" % (s, j)
            if s > 0:
                x = t - [0, 0.014, 0.036, 0.057][j]
                close = key(
                    x,
                    [
                        (0, 0.29),
                        (6.35, 0.42),
                        (7.63, 0.66),
                        (8.6, 0.095),
                        (9.28, 0.74),
                        (10.44, 0.27),
                        (10.939, 0.72),
                        (11.119, 0.462),
                        (11.36, 0.02),
                        (11.59, 0.049),
                        (11.91, 0.087),
                        (12.52, 0.27),
                    ],
                )[0]
                extension = exp(-(((x - 11.305) / 0.151) ** 2))
                spread = [35, 4, -26, -57][j] * (1 - 0.86 * close) + [2, 0, -3, -6][
                    j
                ] * extension
                trail = exp(-(((x - 11.232) / 0.098) ** 2)) * (1 + 0.18 * j)
                pose(id, 0, -(34 * close + [-13, -9, -2, 6][j]), spread)
                pose(id + ".PIP", 0, -(57 * close + 7 + j * 2.6 + 7 * trail), 0)
                pose(id + ".DIP", 0, -(28 * close + 3 + j * 1.85 + 5.5 * trail), 0)
            else:
                grip = (
                    3 * rise
                    + 6 * sweep
                    + 3.1 * exp(-(((t - 7.721 - 0.013 * j) / 0.136) ** 2))
                )
                pose(id, 0, [26, 25, 29, 34][j] + grip * 0.48, 1 - j)
                pose(id + ".PIP", 0, [78, 80, 76, 68][j] + grip * 0.38, 0)
                pose(id + ".DIP", 0, [57, 57, 56, 53][j], 0)
        if s > 0:
            close = key(
                t,
                [
                    (0, 0.28),
                    (6.447, 0.445),
                    (7.68, 0.563),
                    (8.59, 0.105),
                    (9.32, 0.65),
                    (10.431, 0.296),
                    (10.945, 0.64),
                    (11.085, 0.489),
                    (11.329, 0.061),
                    (11.645, 0.023),
                    (11.976, 0.119),
                    (12.54, 0.291),
                ],
            )[0]
            pose("Thumb1.0", 7 - 13 * close, -5 - 19 * close, 24 - 23 * close)
            pose("Thumb1.1", 5, -26 * close, 1 - 3 * close)
            pose("Thumb1.2", 0, -19 * close, 9 - 9 * close)
        else:
            pose("Thumb-1.0", 22, 4, 17)
            pose("Thumb-1.1", 7, -12, 26)
            pose("Thumb-1.2", 0, -14, 12)
        hip = (
            key(
                t,
                [
                    (0, -19, 15, 11),
                    (6.92, -9, 6, -7),
                    (8.7, -23, 14, -8),
                    (9.279, -39, 18, -3),
                    (9.871, -51, 23, 8),
                    (10.303, -58, 23, 8),
                    (10.77, -31, 13, -3),
                    (11.383, -11, 8, -30),
                    (11.8, -10, 9, -31),
                    (12.5, -19, 14, -13),
                    (13.4, -9, 7, 6),
                ],
            )
            if s == 1
            else key(
                t,
                [
                    (0, 9, -12, -6),
                    (6.87, -27, -8, 7),
                    (8.78, -8, -6, 5),
                    (9.247, -24, -15, -8),
                    (9.74, 4, -17, -21),
                    (10.256, 15, -21, -21),
                    (10.711, -14, -17, -23),
                    (11.281, -68, -2, -14),
                    (11.84, -70, -2, -16),
                    (12.6, -21, 6, -5),
                    (13.5, -6, -6, -6),
                ],
            )
        )
        pose("Thigh" + sh, *hip)
        pose(
            "Knee" + sh,
            *key(
                t,
                [
                    (0, 34, 0, 1),
                    (6.75, 23, 0, 0),
                    (8.68, 44 if s > 0 else 17, 0, 0),
                    (9.33, 53 if s > 0 else 31, 0, 3),
                    (10.246, 79 if s < 0 else 69, 0, 3),
                    (10.849, 94 if s < 0 else 44, 0, 2),
                    (11.392, 14 if s > 0 else 103, 0, 1),
                    (11.84, 14 if s > 0 else 105, 0, 2),
                    (13.6, 13, 0, 0),
                ],
            ),
        )
        pose(
            "Ankle" + sh,
            *key(
                t - 0.061 * s,
                [
                    (0, 16, s * 7, 1),
                    (5.6, 22, s * 12, 2),
                    (6.98, 12, s * 6, 1),
                    (8.41, 24, s * 9, 0),
                    (9.34, 6, s * 6, -4 * s),
                    (9.972, 35, s * 14, 6 * s),
                    (10.56, 31, s * 8, 4 * s),
                    (11.02, 23, s * 6, 1),
                    (11.43, 53 if s > 0 else 38, s * 9, 0),
                    (11.96, 47 if s > 0 else 33, s * 11, -2 * s),
                    (13.46, 21, s * 8, 0),
                ],
            ),
        )
    amt = key(
        t,
        [
            (0, 0.025),
            (6.97, 0.028),
            (7.477, 0.102),
            (7.681, 0.541),
            (7.89, 1.026),
            (8.36, 1),
            (9.13, 0.94),
            (9.671, 0.116),
            (10.351, 0.228),
            (10.832, 1.021),
            (11.17, 0.991),
            (13, 1),
        ],
    )[0]
    for j in range(16):
        pose("Rib%02d" % j, 0, 0, (j - 7.5) * 8.88 * amt, scale=0.22 + 0.78 * amt)
    pose(
        "Solstice",
        *key(
            t,
            [
                (0, -4, 0, -5),
                (6.87, 1, 1, -4),
                (7.49, -4, 0, -8),
                (7.815, 4, 2, 4.4),
                (8.116, 1, -1, -2),
                (8.811, -2, 1, -6),
                (9.52, -1, 0, 1.5),
                (10.393, 1, 1, -10),
                (10.82, 3, 0, 2),
                (11.25, -1, 0, 1),
                (11.54, 0.4, 0, 2.3),
                (12.343, 3, 1, -4),
                (13.4, 0, 0, 0),
            ],
        ),
    )


for frame in [1, *range(253, 829), 1051]:
    t = (min(frame, 828) - 1) / sc.render.fps
    world.cache_clear()
    block(t)
# Stabilize IK and overlapping turns on the unit quaternion sphere. The two
# symmetric halves keep the fan click and fingertip release on the audio beat.
for name, samples_for_joint in angles.items():
    p = rig.pose.bones[name]
    sigma = (
        2.52
        if name.startswith(("Arm", "Elbow", "Wrist"))
        else 2.13
        if name.startswith(
            ("Voyager", "Spine", "Neck", "Head", "Thigh", "Knee", "Ankle", "Clavicle")
        )
        else 1.46
        if name.startswith(("Rib", "Solstice", "Finger", "Thumb"))
        else 0.86
    )
    radius = math.ceil(3 * sigma)
    weights = [exp(-0.5 * (j / sigma) ** 2) for j in range(-radius, radius + 1)]
    for i, (stamp, orientation) in enumerate(samples_for_joint):
        delta = V()
        mass = 0.0
        for j in range(max(i - radius, 0), min(i + radius + 1, len(samples_for_joint))):
            otherStamp, other = samples_for_joint[j]
            if abs(stamp - otherStamp) > radius:
                continue
            w = weights[j - i + radius]
            # atan2 keeps the small rotations of a relaxed pose measurable.
            rel = orientation.conjugated() @ other
            axis = V((rel.x, rel.y, rel.z))
            length = axis.length
            delta += axis * (
                (2 * math.atan2(length, rel.w) / length if length > 1.0e-8 else 2) * w
            )
            mass += w
        delta /= mass
        angle = delta.length
        xyz_step = delta * (sin(0.5 * angle) / angle if angle > 1.0e-8 else 0.5)
        p.rotation_quaternion = (
            orientation @ Quaternion((cos(0.5 * angle), *xyz_step))
        ).normalized()
        p.keyframe_insert("rotation_quaternion", frame=stamp)
write_camera(D / "project.json")
rig.animation_data.action.name = "Starlit"

sc.frame_set(490)
ctx.view_layer.update()

for area in ctx.screen.areas:
    if area.type == "VIEW_3D":
        sp = area.spaces.active
        sp.overlay.show_overlays = False
        sp.region_3d.view_location = (0, 0, 1.03)
        sp.region_3d.view_distance = 2.85
        sp.region_3d.view_rotation = V((0, 1, -0.06)).to_track_quat("-Z", "Y")
        sp.shading.type = "SOLID"
        sp.shading.color_type = "TEXTURE"
        sp.shading.show_cavity = True
sc.view_settings.view_transform = "Standard"
print("ASSET", len(pts), len(faces), len(bone), len(mats), flush=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(D / "Haryeon.blend"), compress=True)
bpy.ops.export_scene.gltf(
    filepath=str(A / "dancer.glb"),
    export_format="GLB",
    export_animations=True,
    export_force_sampling=True,
    export_frame_step=1,
    export_skins=True,
    export_animation_mode="ACTIONS",
    export_materials="EXPORT",
    export_yup=True,
    export_cameras=False,
)
d = write_rig(A / "dancer.glb", strips)
print(
    "CLIPS",
    [(a["name"], len(a["channels"])) for a in d["animations"]],
    len(d["skins"][0]["joints"]),
    len(d["materials"]),
    len(d["meshes"]),
)
