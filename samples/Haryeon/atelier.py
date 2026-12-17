"""Haryeon • Blender 4.3 procedural character atelier. Game coordinates +Y up, +Z towards audience."""

import bpy, math, random, os, sys, json, struct
from math import sin, cos, pi, sqrt, exp, radians as rad
from mathutils import Vector as V, Quaternion, Euler
from pathlib import Path

D = Path(__file__).resolve().parent
os.chdir(D)
A = D / "assets"
A.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
sc.frame_start = 1
sc.frame_end = 526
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
head = joint("Head", body, (0, 1.476, 0))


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
    if h == None:
        h = w
    if d == None:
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
    (1.48, 0.005, 0.008, 0, 0.065),
    (1.49, 0.030, 0.044, 0, 0.048),
    (1.508, 0.061, 0.068, 0, 0.035),
    (1.532, 0.088, 0.091, 0, 0.022),
    (1.558, 0.105, 0.108, 0, 0.012),
    (1.582, 0.114, 0.117, 0, 0.005),
    (1.607, 0.118, 0.122, 0, 0),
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
        nose = 0.015 * exp(
            -(((y - 1.554) / 0.012) ** 2) - (x / 0.011) ** 2
        ) + 0.006 * exp(-(((y - 1.571) / 0.022) ** 2) - (x / 0.014) ** 2)
        eye = 0.003 * exp(
            -(((y - 1.596) / 0.021) ** 2) - ((abs(x) - 0.051) / 0.031) ** 2
        )
        lip = 0.004 * exp(-(((y - 1.526) / 0.012) ** 2) - (x / 0.026) ** 2)
        z += (nose + eye + lip) * front
        front = front**0.73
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
            (1.572, 0.542),
            (1.594, 0.449),
            (1.615, 0.366),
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
        0.112 * min(1, d / 0.019)
        + 3.94 * max(0, d - 0.019)
        + 0.032 * smooth((d - 0.082) / 0.027)
    )
    dx = min(lim, lerp(eyes, 4.52 * d, smooth((1.572 - y) / 0.02)))
    return (0.50 + math.copysign(dx, x), 1 - interp)


def expression(t, u):
    x, y, z = headPoint(t, u)
    if abs(u - 0.5) > 0.25:
        return head
    eyes = (
        smooth((abs(x) - 0.006) / 0.017)
        * smooth((0.114 - abs(x)) / 0.017)
        * smooth((y - 1.55) / 0.025)
        * smooth((1.633 - y) / 0.018)
    )
    mouth = (
        smooth((0.053 - abs(x)) / 0.021)
        * smooth((y - 1.492) / 0.021)
        * smooth((1.551 - y) / 0.017)
    )
    return {
        head: 1 - eyes - mouth,
        ("Eye1" if x >= 0 else "Eye-1"): eyes,
        "Smile": mouth,
    }


grid(expression, "Portrait", 81, 114, headPoint, faceUV, False)


# head cap and layered curved locks
def cap(v, u):
    a = TAU * u
    t = 0.001 + v * (1.15 + 1.05 * (1 - cos(a)) * 0.5 + 0.11 * sin(a * 5))
    return (
        0.137 * sin(t) * sin(a),
        1.625 + 0.163 * cos(t),
        0.144 * sin(t) * cos(a) - 0.016,
    )


grid(head, hair, 21, 56, cap, 5, True, True)


def strand(b, rows, c=hair, thin=0.44, streak=True):
    tube(b, c, rows, 12, thin, 5)
    if streak:
        rows2 = [
            (x - w * 0.22, y, z + w * thin * 0.967, w * 0.051) for x, y, z, w in rows
        ]
        tube(b, sheen, rows2, 5, 0.33, 5)


def lock(b, rows, c, thin=0.32, stripe=True):
    strand(b, rows, c, thin, False)
    if stripe:
        for z in [-0.57, 0.36]:
            parts = [
                (x + z * w, y, d + 0.88 * thin * w, max(0.00008, w * 0.021))
                for x, y, d, w in rows
            ]
            tube(b, "413e68" if z < 0 else ink, parts, 5, 0.54, 5)


# Flared swept fringe with an offset part, fine tips, and flowing side locks.
for s in [-1, 1]:
    for j in range(5):
        w = [0.019, 0.025, 0.027, 0.024, 0.025][j]
        y = [1.632, 1.645, 1.646, 1.613, 1.571][j] + (0.006 if s > 0 else 0)
        # Short fine tips peel away from the forehead instead of crossing the eyes.
        x = [0.028, 0.058, 0.094, 0.119, 0.135][j]
        side = 0.013 * (1 - j / 4)
        rows = [
            (0.014, 1.752, -0.036, 0.001),
            (0.018 + s * (0.019 + j * 0.007), 1.75, 0.061, w),
            (0.019 + s * (0.021 + j * 0.013), 1.720, 0.114 - j * 0.009, w * 1.24),
            (side + s * (0.011 + 0.021 * j), 1.689, 0.142 - j * 0.011, w * 1.09),
            (
                side + s * (x * 0.68),
                1.669 + (y - 1.64) * 0.42,
                0.146 - j * 0.009,
                w * 0.76,
            ),
            (side + s * (x * 0.83), y + 0.015, 0.139 - j * 0.01, w * 0.36),
            (side + s * x, y, 0.134 - j * 0.01, 0.0002),
        ]
        lock(head, rows, [hair, "302d54", "2c284e", hair, ink][j], 0.49, j < 3)
    for j in range(3):
        lock(
            head,
            [
                (0.012 * s, 1.746, -0.02, 0.013),
                (0.089 * s, 1.726, 0.065, 0.032),
                (0.122 * s, 1.66, 0.067 - 0.025 * j, 0.026),
                ((0.105 + 0.009 * j) * s, 1.594, 0.076 - 0.028 * j, 0.019),
                ((0.112 + 0.016 * j) * s, 1.534, 0.088 - 0.022 * j, 0.014),
                ((0.095 + 0.019 * j) * s, 1.478, 0.094 - 0.02 * j, 0.012),
                ((0.125 + 0.018 * j) * s, 1.418 - 0.012 * j, 0.092 - 0.058 * j, 0.007),
                ((0.15 + 0.019 * j) * s, 1.385 - 0.014 * j, 0.046, 0.00016),
            ],
            ink if j == 2 else hair,
            0.54,
        )
    for j in range(6):
        a = 1.37 + j * 0.31
        strand(
            head,
            [
                (0.02 * s, 1.752, -0.02, 0.012),
                (0.099 * s * sin(a), 1.734, 0.101 * cos(a) - 0.02, 0.035),
                (0.135 * s * sin(a), 1.64, 0.137 * cos(a) - 0.024, 0.043),
                (0.12 * s * sin(a), 1.524, 0.119 * cos(a) - 0.023, 0.032),
                (
                    0.110 * s * sin(a),
                    1.459 + 0.037 * cos(j),
                    0.083 * cos(a) - 0.019,
                    0.016,
                ),
                (
                    0.137 * s * sin(a),
                    1.417 + 0.037 * cos(j),
                    0.086 * cos(a) - 0.016,
                    0.0001,
                ),
            ],
            hair,
            0.72,
            False,
        )
    ear = joint("Earring" + str(s), head, (s * 0.119, 1.552, 0.05))
    line(ear, gold, (s * 0.12, 1.555, 0.053), (s * 0.131, 1.46, 0.069), 0.0019)
    orb(ear, lightgold, s * 0.12, 1.55, 0.053, 0.007, tag=1)
    jewel(ear, 0.131 * s, 1.463, 0.07, 0.54)
    tube(
        ear,
        red,
        [
            (0.13 * s, 1.46, 0.068, 0.004),
            (0.133 * s, 1.437, 0.07, 0.006),
            (0.136 * s, 1.408, 0.071, 0.0021),
        ],
        7,
        0.72,
    )
lock(
    head,
    [
        (0.019, 1.76, 0.016, 0.005),
        (0.012, 1.752, 0.089, 0.023),
        (-0.016, 1.681, 0.147, 0.018),
        (-0.042, 1.643, 0.142, 0.009),
        (-0.069, 1.634, 0.136, 0.0001),
    ],
    "2c2957",
    0.34,
)
lock(
    head,
    [
        (0.02, 1.779, 0.016, 0.0005),
        (0.041, 1.796, 0.064, 0.002),
        (0.056, 1.777, 0.094, 0.002),
        (0.059, 1.752, 0.107, 0.0002),
    ],
    sheen,
    0.8,
    False,
)
lock(
    head,
    [
        (-0.001, 1.769, 0.046, 0.001),
        (-0.063, 1.76, 0.095, 0.0016),
        (-0.116, 1.708, 0.097, 0.002),
        (-0.124, 1.581, 0.102, 0.0001),
    ],
    sheen,
    0.72,
    False,
)
for j in range(3):
    lock(
        head,
        [
            (-0.025, 1.753, 0.007, 0.007),
            (-0.071 - j * 0.009, 1.737, 0.072, 0.018),
            (-0.091 - j * 0.011, 1.705, 0.10, 0.018),
            (-0.111 - j * 0.006, 1.641, 0.093, 0.014),
            (-0.098 - j * 0.009, 1.584, 0.091, 0.006),
            (-0.12 - j * 0.004, 1.536, 0.103, 0.00004),
        ],
        "252344",
        0.69,
    )
# Curls around the crown and along the cheek
for s in [-1, 1]:
    lock(
        head,
        [
            (0.075 * s, 1.71, 0.05, 0.003),
            (0.127 * s, 1.638, 0.085, 0.0032),
            (0.137 * s, 1.55, 0.09, 0.003),
            (0.144 * s, 1.49, 0.11, 0.0022),
            (0.182 * s, 1.45, 0.087, 0.0013),
            (0.199 * s, 1.478, 0.061, 0.0001),
        ],
        hair,
        0.68,
        False,
    )
flower(head, 0.111, 1.711, 0.114, 1.04)
flower(head, 0.142, 1.668, 0.093, 0.64)
for j in range(4):
    tube(
        head,
        gold,
        [
            (0.124, 1.692, 0.079, 0.005),
            (0.154 + j * 0.004, 1.713 - j * 0.007, 0.078, 0.009),
            (0.178 + j * 0.009, 1.756 - j * 0.021, 0.068, 0.0001),
        ],
        7,
        0.24,
        1,
    )
orb(head, red, 0, 1.749, -0.108, 0.069, 0.067, 0.051, 0)
band(head, gold, 1.77, 0.063, 0.054, 0.016, -0.114)
# high ponytail, 4-link chain with teal lining and red filaments
anchors = [
    (0, 1.748, -0.126),
    (0.18, 1.728, -0.30),
    (0.364, 1.505, -0.406),
    (0.61, 1.278, -0.473),
]
for i, a in enumerate(anchors):
    joint("Silk" + str(i), head if i == 0 else "Silk" + str(i - 1), a)


def silk(v, u):
    t = min(3, v * 4.3)
    j = int(t)
    if j >= 3:
        return "Silk3"
    return {"Silk" + str(j): 1 - (t - j), "Silk" + str(j + 1): t - j}


for j in range(23):
    k = (j - 11) / 11
    path = []
    for i in range(34):
        t = i / 33
        x = (
            (0.907 + 0.19 * sin(j * 2.35)) * t
            + 0.069 * sin(t * TAU * 1.3)
            + k * (0.021 + 0.12 * t)
        )
        y = (
            1.753
            + 0.113 * sin(t * TAU * 1.2)
            - (0.749 + 0.149 * cos(j * 1.2)) * t
            + 0.041 * k
            + 0.072 * t * sin(j + t * 9)
        )
        z = -0.13 - 0.382 * sin(2.12 * t) + 0.031 * cos(t * 6 + j)
        path.append(
            (
                x,
                y,
                z,
                max(
                    0.0004,
                    smooth(t / 0.085)
                    * (0.046 + 0.020 * cos(j))
                    * sin((0.18 + 0.82 * t) * pi) ** 0.90,
                ),
            )
        )
    strand(
        silk,
        path,
        [ink, hair, teal, sheen, hair, "157b94", hair][j % 7],
        0.56,
        j % 4 == 0,
    )

for j in range(4):
    lockPath = []
    for i in range(41):
        t = i / 40
        x = 0.962 * t + 0.084 * sin(7.13 * t) + (-0.084 + j * 0.048) * smooth(t / 0.21)
        y = (
            1.74
            + 0.132 * sin(t * 7.72)
            - 0.76 * t
            + 0.035 * (j - 1.5) * smooth(t / 0.21)
        )
        z = -0.137 - 0.382 * sin(2.1 * t) + 0.011 * j
        lockPath.append(
            (
                x,
                y,
                z,
                max(
                    0.0006,
                    smooth(t / 0.088) * 0.081 * sin((0.11 + 0.89 * t) * pi) ** 0.79,
                ),
            )
        )
    strand(silk, lockPath, [ink, hair, hair, "15416b"][j], 0.61, False)

# Fine flyaway hair, a satin bow and its gold binding.
for s in (-1, 1):
    tube(
        head,
        red,
        [
            (0, 1.74, -0.13, 0.015),
            (0.074 * s, 1.803, -0.133, 0.039),
            (0.103 * s, 1.791, -0.141, 0.024),
            (0.04 * s, 1.744, -0.133, 0.022),
        ],
        11,
        0.47,
    )
    tube(
        head,
        gold,
        [
            (0, 1.742, -0.12, 0.0026),
            (0.074 * s, 1.806, -0.112, 0.003),
            (0.112 * s, 1.789, -0.132, 0.002),
            (0.04 * s, 1.744, -0.108, 0.001),
        ],
        6,
        tag=1,
    )
for j in range(12):
    rows = []
    for i in range(31):
        t = i / 30
        rows.append(
            (
                0.99 * t + 0.056 * sin(7 * t) + 0.074 * sin(13 * t + j) * t,
                1.744
                + 0.116 * sin(t * 7)
                - 0.71 * t
                + (0.11 * cos(j) - 0.07) * sin(t * 8.74),
                -0.10 - 0.331 * sin(2.1 * t) + 0.066 * cos(j) * t,
                0.00009 + 0.003 * (sin(pi * t) ** 0.48),
            )
        )
    tube(silk, ["534d88", "2b2751", "23aab8", "16204b"][j % 4], rows, 5, 0.46, 5)

# Tunic, collar, wrap sash and a pleated overskirt
loft(
    body,
    skin,
    [
        (1.309, 0.114, 0.067),
        (1.392, 0.078, 0.058),
        (1.423, 0.053, 0.052),
        (1.531, 0.049, 0.045),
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
        (1.246, 0.157, 0.119, 0, 0.014),
        (1.266, 0.163, 0.117, 0, 0.014),
        (1.295, 0.166, 0.11, 0, 0.012),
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
        (1.337, 0.188, 0.111),
        (1.378, 0.168, 0.084),
        (1.416, 0.091, 0.064),
        (1.438, 0.061, 0.056),
        (1.463, 0.058, 0.055),
    ],
    44,
)
band(body, gold, 1.46, 0.059, 0.056, 0.008)
band(body, gold, 1.42, 0.083, 0.067, 0.009)
jewel(body, 0, 1.383, 0.089, 0.8)
for s in [-1, 1]:
    for k, c in enumerate([navy, gold]):
        path = [
            (s * 0.113, 1.397, 0.074),
            (s * 0.083, 1.357, 0.101),
            (s * 0.045, 1.307, 0.127),
            (s * 0.007, 1.253, 0.141),
            (-s * 0.051, 1.19, 0.109),
            (-s * 0.078, 1.122, 0.075),
        ]
        tube(
            body,
            c,
            [(x, y, z + 0.011 * k, 0.019 if not k else 0.0026) for x, y, z in path],
            10,
            0.47,
            1 if k else 0,
        )
    for j in range(3):
        orb(
            body,
            lightgold,
            0.129 * s - j * 0.013 * s,
            1.242 - j * 0.036,
            0.093,
            0.005,
            0.009,
            0.006,
            1,
            n=7,
            turn=-s * 0.44,
        )
    tube(
        body,
        gold,
        [
            (s * 0.15, 1.32, 0.056, 0.006),
            (s * 0.14, 1.25, 0.078, 0.008),
            (s * 0.087, 1.18, 0.091, 0.007),
            (s * 0.071, 1.122, 0.075, 0.004),
        ],
        9,
        0.61,
        1,
    )
loft(
    body,
    "Crimson",
    [
        (0.932, 0.168, 0.11),
        (0.986, 0.155, 0.113),
        (1.047, 0.14, 0.102),
        (1.108, 0.124, 0.096),
        (1.152, 0.13, 0.099),
    ],
    42,
)
for k in range(4):
    band(
        body,
        [gold, "Crimson", wine, gold][k],
        [0.992, 1.031, 1.069, 1.105][k],
        0.159 - k * 0.008,
        0.116 - k * 0.004,
        [0.014, 0.058, 0.046, 0.012][k],
    )
for s in [-1, 1]:
    tube(
        body,
        rose,
        [
            (s * 0.155, 1.056, 0, 0.013),
            (s * 0.12, 1.073, 0.08, 0.012),
            (s * 0.055, 1.05, 0.112, 0.012),
            (0, 1.053, 0.13, 0.009),
        ],
        8,
    )
jewel(body, 0.004, 1.044, 0.131, 1.04)
flower(body, -0.12, 1.023, 0.09, 0.81)
for j in range(8):
    t = TAU * j / 8
    tube(
        body,
        gold,
        [
            (0.116, 0.99, 0.104, 0.004),
            (0.116 + 0.035 * cos(t), 0.99 + 0.035 * sin(t), 0.106, 0.007),
            (0.116 + 0.071 * cos(t), 0.99 + 0.071 * sin(t), 0.107, 0.0004),
        ],
        7,
        0.4,
        1,
    )
jewel(body, 0.116, 0.99, 0.112, 0.84)
for j in range(9):
    x = 0.039 * (j - 4)
    a = x / 0.19
    orb(
        body,
        lightgold,
        x,
        1.34 - 0.012 * cos(a * 2),
        0.115 * sqrt(1 - a * a),
        0.003,
        0.013 if j % 2 else 0.007,
        0.003,
        1,
        6,
        turn=0.33 * a,
    )
band(body, gold, 1.441, 0.065, 0.061, 0.004)
for s in (-1, 1):
    for k in (1, 2):
        path = [
            (s * 0.151, 1.047, 0.044),
            (s * 0.131, 1.003, 0.099),
            (s * 0.067, 0.977 - 0.022 * k, 0.156),
            (s * 0.018, 0.999, 0.146),
        ]
        tube(body, gold, [(x, y, z, 0.0021) for x, y, z in path], 6, tag=1)
        jewel(body, s * 0.07, 0.941, 0.159, 0.42)
# Skirt, a ring of split panels and borders, scalloped haori tails
for j, (c, h, w) in enumerate(
    [
        (ink, 0.737, 0.288),
        (lilac, 0.755, 0.303),
        (ivory, 0.784, 0.307),
        (gold, 0.800, 0.309),
        (blue, 0.819, 0.307),
        (gold, 0.831, 0.307),
        (deep, 0.846, 0.304),
    ]
):

    def bell(v, u):
        t = TAU * u
        a = 1 + 0.038 * cos(t * 14) * v
        return (
            sin(t) * lerp(0.157, w, v) * a,
            lerp(1.003, h, v) + 0.013 * sin(t * 7) * v + 0.031 * v * sin(t * 2),
            cos(t) * lerp(0.111, w * 0.88, v) * a,
        )

    if j == 6:
        grid(
            root,
            "Silk",
            11,
            112,
            bell,
            lambda v, u: atlas(1, v, 1 - abs(4 * u - 2 * int(2 * u) - 1)),
            True,
            True,
        )
    else:
        grid(root, c, 6, 112, bell, 0 if c != gold else 1, True, True)
for j in range(10):
    s = -1 if j % 2 else 1
    theta = s * (0.565 + (j // 2) * 0.592)
    length = [0.291, 0.452, 0.670, 0.792, 0.766][j // 2]
    b = joint("Hem" + str(j), root, (0.144 * sin(theta), 0.974, 0.113 * cos(theta)))

    def leaf(v, u):
        t = (
            theta
            + (u - 0.5) * (0.69 - 0.12 * v * v)
            + s * 0.14 * sin(3 * v)
            + 0.06 * sin(6 * v) * v
        )
        d = 0.163 + 0.196 * sin(v * 1.57) + length * 0.35 * v * v
        return (
            d * sin(t),
            0.989 - length * v + 0.074 * v**3 * abs(2 * u - 1),
            d * (0.74 + 0.13 * v) * cos(t) - v * v * 0.12,
        )

    def dye(i, k):
        if i in (12, 15) or k in (0, 11):
            return gold
        if i > 12:
            return teal
        if i in (9, 10, 11) and abs(k - 5.5) < 1.51:
            return aqua
        return [ivory, blue, deep, teal, deep][j // 2]

    grid(
        b,
        "Silk",
        18,
        14,
        leaf,
        lambda v, u: atlas([0, 2, 1, 0, 2][j // 2], v, u),
        False,
        True,
    )
    for edge in (0, 1):
        tube(b, gold, [(*leaf(p / 15, edge), 0.0036) for p in range(16)], 6, 0.92, 1)
    jewel(b, *leaf(0.913, 0.5), 0.44)
for s in [-1, 1]:
    b = joint("Bow" + str(s), root, (s * 0.124, 1.026, 0.061))
    x = s * 0.146
    tube(
        b,
        red,
        [
            (x, 1.027, 0.061, 0.024),
            (x + s * 0.04, 0.922, 0.155, 0.029),
            (x + s * 0.105, 0.805, 0.226, 0.024),
            (x + s * 0.14, 0.685, 0.234, 0.022),
            (x + s * 0.095, 0.569, 0.247, 0.018),
            (x + s * 0.154, 0.461, 0.25, 0.0001),
        ],
        10,
        0.28,
    )
    for j in range(3):
        jewel(b, x + s * (0.03 + 0.022 * j), 0.971 - 0.043 * j, 0.14 + 0.035 * j, 0.42)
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
    loft(
        thigh,
        "Night",
        [
            (0.665, 0.076, 0.082, x, 0.014),
            (0.59, 0.065, 0.069, x, 0.012),
            (0.536, 0.054, 0.063, x, 0.013),
            (0.505, 0.055, 0.055, x, 0.017),
            (0.471, 0.045, 0.039, x, 0.017),
        ],
        24,
    )
    for h, c in [(0.667, gold), (0.644, ink), (0.631, gold)]:
        band(thigh, c, h, 0.079, 0.085, 0.009, 0.014, x)
    orb(shin, navy, x, 0.51, 0.018, 0.055, 0.055, 0.055, n=16)
    loft(
        shin,
        navy,
        [
            (0.514, 0.055, 0.055, x, 0.016),
            (0.461, 0.052, 0.059, x, 0.003),
            (0.386, 0.055, 0.061, x, -0.01),
            (0.25, 0.04, 0.044, x, 0),
            (0.125, 0.034, 0.036, x, 0),
        ],
        26,
    )
    loft(
        shin,
        "Night",
        [
            (0.437, 0.059, 0.068, x, -0.008),
            (0.39, 0.061, 0.07, x, -0.01),
            (0.28, 0.049, 0.052, x, -0.004),
            (0.177, 0.041, 0.045, x, 0),
            (0.105, 0.04, 0.046, x, 0),
        ],
        24,
    )
    for h in [0.439, 0.42, 0.171, 0.148]:
        band(
            shin,
            gold,
            h,
            0.062 if h > 0.2 else 0.045,
            0.071 if h > 0.2 else 0.047,
            0.011,
            -0.007 if h > 0.2 else 0,
            x,
        )
    for m in (-1, 1):
        tube(
            shin,
            gold,
            [
                (x + 0.05 * m, 0.437, 0.038, 0.006),
                (x + 0.012 * m, 0.387, 0.06, 0.008),
                (x + 0.032 * m, 0.303, 0.042, 0.004),
                (x + 0.019 * m, 0.205, 0.042, 0.005),
                (x, 0.151, 0.047, 0.006),
            ],
            7,
            tag=1,
        )
    jewel(shin, x, 0.383, 0.059, 0.81)
    orb(foot, ink, x, 0.104, 0.013, 0.042, 0.061, 0.064)
    orb(foot, navy, x, 0.068, 0.067, 0.052, 0.043, 0.111)
    orb(foot, ink, x, 0.026, -0.018, 0.03, 0.044, 0.026)
    orb(foot, gold, x, 0.048, 0.091, 0.054, 0.031, 0.097, 1, 16)
    orb(foot, navy, x, 0.067, 0.09, 0.052, 0.035, 0.092)
    jewel(foot, x, 0.102, 0.092, 0.65)
    # arms, gathered sleeve cap, fitted undergloves and wide embroidered silk
    arm = joint("Arm" + str(s), body, (0.16 * s, 1.349, 0))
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
                (0.117, 0.029),
                (0.169, 0.070),
                (0.213, 0.068),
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
        upper = smooth(v / 0.15)
        return {body: 1 - upper, arm: upper * (1 - elbow), low: elbow}

    grid(
        armBlend,
        "Silk",
        39,
        25,
        armShape,
        lambda v, u: atlas(0, v, abs(u * 2 - 1)),
        False,
        s < 0,
    )
    cuff(arm, deep, 0.19, 0.265, 0.082, 0.073)
    for k in (0.191, 0.221, 0.26):
        cuff(
            arm,
            gold,
            k,
            k + 0.006,
            0.084 if k < 0.24 else 0.075,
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
    sleeve = joint("Sleeve" + str(s), arm, (0.256 * s, 1.349, 0.01))

    def sleev(v, u):
        t = TAU * (u + 0.5)
        ext = 0.368 * v**1.36 * (1.0 - cos(t)) * 0.5
        cuff = smooth((v - 0.53) / 0.47)
        return (
            s
            * (
                0.242
                + 0.21 * v
                + ext * 0.30
                + cuff * 0.049 * cos(4 * t)
                + 0.01 * sin(6 * t) * v
            ),
            1.35 + cos(t) * (0.07 + 0.032 * v) - ext + 0.023 * sin(t * 4) * v,
            0.011 + sin(t) * (0.073 + v * 0.115) + 0.02 * v * v * sin(t * 3),
        )

    def drape(v, u):
        w = smooth(v * 1.58) * (0.32 + 0.68 * (1 + cos(TAU * u)) * 0.5)
        return {sleeve: w, arm: 1 - w}

    for k in range(2):

        def ss(v):
            return 0.74 * v if k == 0 else 0.74 + 0.26 * v

        grid(
            lambda v, u: drape(ss(v), u),
            "Silk",
            14,
            76,
            lambda v, u: sleev(ss(v), u),
            lambda v, u: atlas(
                k * 2, v if not k else 0.37 + 0.63 * v, 1 - abs(2 * u - 1)
            ),
            False,
            s < 0,
        )
    # The trim follows exactly the same two bone weights as the flared fabric.
    for k in (0, 0.94):

        def trim(v, u):
            x, y, z = sleev(0.74 + 0.263 * (k + v * 0.052), u)
            return (
                x + 0.001 * s,
                y + 0.002 * cos(TAU * u + pi),
                z + 0.002 * sin(TAU * u + pi),
            )

        grid(
            lambda v, u: drape(0.74 + 0.263 * (k + v * 0.052), u),
            gold,
            2,
            76,
            trim,
            1,
            False,
            s < 0,
        )
    # Single open hand with independent tapered fingertips.
    orb(hand, skin, 0.716 * s, 1.349, 0.024, 0.052, 0.037, 0.019, 4, 16)
    for k in range(4):
        length = [0.074, 0.082, 0.073, 0.056][k]
        y = 1.376 - k * 0.017
        a = joint("Finger%s.%d" % (s, k), hand, (0.747 * s, y, 0.024))
        d = (1.4 - k) * 0.009
        if s == 1:
            data = [
                (0.737, y, 0.026, 0.0104),
                (0.757, y, 0.027, 0.0102),
                (0.75 + 0.46 * length, y + 0.41 * d, 0.035, 0.009),
                (0.75 + length, y + d, 0.035 + 0.004 * k, 0.0062),
                (0.755 + length, y + d, 0.034 + 0.004 * k, 0.001),
            ]
        else:
            data = [
                (0.737, y, 0.024, 0.0115),
                (0.764, y, 0.027, 0.011),
                (0.78, y, 0.047, 0.010),
                (0.769, y, 0.066, 0.009),
                (0.749, y, 0.064, 0.007),
            ]
        tube(
            a, skin, [(s * x, Y, Z, w) for x, Y, Z, w in data], 10, 1, 4, ref=(0, 1, 0)
        )
    tube(
        hand,
        skin,
        [
            (0.706 * s, 1.362, 0.025, 0.018),
            (0.722 * s, 1.389, 0.048, 0.014),
            (0.744 * s, 1.407, 0.058, 0.012),
            (0.753 * s, 1.424 if s > 0 else 1.399, 0.062, 0.006),
        ],
        9,
        1,
        4,
    )
# Celestial folding fan. Sixteen independent ribs open about a common pin.
fan = joint("Solstice", "Wrist-1", (-0.757, 1.349, 0.045))
line(fan, gold, (-0.757, 1.247, 0.045), (-0.757, 1.437, 0.045), 0.009)
jewel(fan, -0.757, 1.354, 0.066, 0.69)
for j in range(16):
    b = joint("Rib%02d" % j, fan, (-0.757, 1.35, 0.045))

    def panel(t, u):
        a = (u - 0.5) * 0.164
        radius = 0.078 + t * 0.329
        return (
            -0.757 + radius * sin(a),
            1.35 + radius * cos(a),
            0.045 + 0.0065 * abs(2 * u - 1) + j * 0.00023,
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
    line(b, gold, (-0.757, 1.35, 0.061), (-0.757, 1.759, 0.061), 0.0026)
    orb(b, lightgold, -0.757, 1.744, 0.065, 0.006, 0.017, 0.004, 1, 6)
    orb(b, mint, -0.757, 1.636, 0.066, 0.008, 0.016, 0.005, 3, 7)
    for s in (-1, 1):
        tube(
            b,
            gold,
            [
                (-0.757, 1.611, 0.057, 0.001),
                (-0.757 + s * 0.014, 1.622, 0.058, 0.003),
                (-0.757 + s * 0.016, 1.646, 0.058, 0.0016),
                (-0.757, 1.662, 0.057, 0.0007),
            ],
            5,
            tag=1,
        )
        tube(
            b,
            teal,
            [
                (-0.757, 1.70, 0.058, 0.001),
                (-0.757 + s * 0.014, 1.711, 0.059, 0.004),
                (-0.757 + s * 0.021, 1.724, 0.06, 0.0001),
            ],
            5,
            tag=1,
        )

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
    if type(w) == str:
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
for l in mesh.loops:
    uv.data[l.index].uv = params[l.vertex_index]


def ease(a, b, t):
    v = min(1, max(0, (t - a) / (b - a)))
    return v * v * (3 - 2 * v)


def key(t, rows):
    if t < rows[0][0]:
        return list(rows[0][1:])
    for a, b in zip(rows, rows[1:]):
        if t <= b[0]:
            u = (t - a[0]) / (b[0] - a[0])
            offset = rows.index(a)
            prev = rows[max(offset - 1, 0)]
            after = rows[min(offset + 2, len(rows) - 1)]
            return [
                lerp(x, y, smooth(u))
                + 0.66
                * (b[0] - a[0])
                * u
                * (1 - u)
                * (
                    (y - p) * (1 - u) / (b[0] - prev[0])
                    - (q - x) * u / (after[0] - a[0])
                )
                for p, x, y, q in zip(prev[1:], a[1:], b[1:], after[1:])
            ]
    return list(rows[-1][1:])


C = Quaternion((1, 0, 0), pi / 2)
rest = armData.bones[root].matrix_local.to_quaternion()
T = rest.inverted() @ C
prev = {}


def pose(n, x=0, y=0, z=0, move=None, scale=None):
    p = rig.pose.bones[n]
    q = T @ Euler(tuple(map(rad, (x, y, z))), "XYZ").to_quaternion() @ T.inverted()
    if n in prev and q.dot(prev[n]) < 0:
        q.negate()
    prev[n] = q
    p.rotation_quaternion = q
    p.keyframe_insert("rotation_quaternion", frame=frame)
    if move is not None:
        p.location = T @ V(move)
        p.keyframe_insert("location", frame=frame)
    if scale is not None:
        p.scale = (1, scale, 1)
        p.keyframe_insert("scale", frame=frame)


for frame in sorted(set([1, *range(145, 407, 2), *range(407, 527, 3), 526])):
    t = frame / 30 - 1 / 30
    # Entrance, fan unfurl, turn, aerial reach
    pitch, yaw, roll, lift = key(
        t,
        [
            (0, 4, -166, 11, 0.25),
            (5.32, 4, -166, 11, 0.25),
            (6.56, -2, -38, 2, 0.04),
            (7.25, 3, 9, -4, -0.012),
            (8.16, 0, 14, 2, 0.024),
            (8.94, -4, 20, -7, 0.04),
            (9.35, 2, -14, 6, -0.048),
            (10.58, -6, -378, -12, 0.155),
            (11.2, 1, -344, 4, 0.042),
            (12, 3, -337, 9, 0.075),
            (13, 0, -360, 0, 0.015),
            (17.5, 0, -360, 0, 0.015),
        ],
    )
    pose(root, pitch, yaw, roll, move=(0, lift + 0.014 * sin(t * 3.4), 0))
    pose(
        body,
        *key(
            t,
            [
                (0, 1, -16, -7),
                (6.7, 1, 8, 1),
                (7.5, -2, 1, -6),
                (8.5, -5, -5, -3),
                (9.3, 8, 16, 9),
                (10.54, -12, -18, -4),
                (11.1, 1, -4, -5),
                (12.3, -2, -9, -7),
                (13.3, -2, 1, 0),
            ],
        ),
    )
    neck = key(
        t,
        [
            (0, 8, -25, 8),
            (6.6, 12, 3, 3),
            (7.34, 11, -8, 11),
            (8.01, -6, -11, -4),
            (8.82, 0, -10, 6),
            (9.49, 9, -31, 3),
            (10.47, 1, 19, 11),
            (11.17, -4, -12, -10),
            (12.3, 4, -21, -12),
            (13.4, 0, 0, 1),
        ],
    )
    pose(head, neck[0] + sin(t * 3) * 1.8, neck[1], neck[2])
    pose(
        "Smile",
        scale=0.46
        + 0.50 * ease(7.5, 8.13, t)
        - 0.34 * ease(8.47, 9.51, t)
        + 0.35 * ease(10.24, 11.27, t)
        + 0.032 * sin(7 * t),
    )
    for s in (-1, 1):
        sh = str(s)
        blink = (
            ease(7.32, 7.72, t)
            * (1 - exp(-(((t - 8.78) / 0.067) ** 2)))
            * (1 - exp(-(((t - 10.05) / 0.12) ** 2)))
        )
        pose("Eye" + sh, scale=0.075 + 0.925 * blink)
        pose(
            "Earring" + sh,
            7 * sin(t * 5),
            0,
            11 * sin(5 * t + s) + 28 * exp(-(((t - 10.1) / 0.66) ** 2)),
        )
        if s < 0:
            arm = key(
                t,
                [
                    (0, 0, 17, -16),
                    (6.53, -12, 26, 50),
                    (7.2, -15, 40, 54),
                    (7.48, -15, 46, 38),
                    (8.32, 7, 15, -15),
                    (8.83, 9, 0, -22),
                    (9.32, 8, 31, 18),
                    (10.12, 0, -26, -42),
                    (10.64, 7, 22, 7),
                    (11.4, 11, 7, -14),
                    (12.4, 6, 2, -22),
                    (13.4, 7, 20, 12),
                ],
            )
            low = key(
                t,
                [
                    (0, 0, 12, -17),
                    (6.82, 3, 38, -62),
                    (7.44, 0, 53, -73),
                    (8.35, -9, 10, -18),
                    (9.51, 0, 10, -18),
                    (10.34, 0, 40, -38),
                    (11, 0, 7, -9),
                    (13.42, -4, 14, -29),
                ],
            )
            hand = key(
                t,
                [
                    (0, 0, -14, 16),
                    (7.56, 0, -109, 26),
                    (8.38, 0, -42, 47),
                    (9.2, 0, -17, 47),
                    (10.14, 18, 5, 40),
                    (10.80, 5, -37, 8),
                    (11.69, -8, -28, 28),
                    (13.42, -1, -27, 30),
                ],
            )
        else:
            arm = key(
                t,
                [
                    (0, -4, 10, -56),
                    (6.90, -12, -18, -53),
                    (7.86, -5, -26, -42),
                    (8.74, -4, -16, -16),
                    (9.42, 16, -42, -35),
                    (10.27, -9, 4, -11),
                    (10.64, -6, -16, -22),
                    (11.28, 5, -46, -17),
                    (12.35, 3, -57, -11),
                    (13.44, 3, -19, -41),
                ],
            )
            low = key(
                t,
                [
                    (0, 0, -34, 5),
                    (6.78, 0, -55, -16),
                    (8.67, 0, -5, 9),
                    (9.4, -42, -85, -11),
                    (10.1, 0, -15, 2),
                    (10.71, 0, 2, 3),
                    (11.44, 0, -20, 14),
                    (12.32, 0, -17, 16),
                    (13.57, 0, -25, -19),
                ],
            )
            hand = key(
                t,
                [
                    (0, 0, 8, 0),
                    (8.49, 36, 10, -19),
                    (10.08, 78, 0, 15),
                    (11.45, 43, 35, 21),
                    (12.25, 57, 37, 14),
                    (13.36, 24, 12, -17),
                ],
            )
        # Offset shoulder, elbow and wrist timing, with an accent in the reach.
        weight = exp(-(((t - 11.16) / 0.54) ** 2))
        swing = exp(-(((t - 9.77) / 0.57) ** 2))
        arm[0] += s * 6 * sin(3 * t + 0.17) - 9 * swing
        arm[2] += s * (6 * sin(3 * t) - 19 * weight) - 5 * swing
        low[2] += s * (9 + 7 * weight + 4 * sin(t * 3 - 0.7))
        low[1] += -s * 8 - s * 5 * sin(3 * t - 0.82)
        hand[0] += 6 * sin(t * 4 - 1)
        hand[1] += s * 11 * sin(t * 3.7 - 0.83)
        hand[2] += s * (9 * sin(3 * t - 1.4) - 5 * weight)
        pose("Arm" + sh, *arm)
        pose("Elbow" + sh, *low)
        pose("Wrist" + sh, *hand)
        for j in range(4):
            pose(
                "Finger" + sh + "." + str(j),
                0,
                (20 * sin(t * 2.36 - j * 0.44) + 21) * (1 - ease(10.4, 11.27, t))
                + 6 * sin(t * 4.5 - j * 0.58)
                - 5 * j
                if s == 1
                else 0,
                (1.5 - j) * (4 + 3 * weight) if s == 1 else 0,
            )
        pose(
            "Sleeve" + sh,
            9 * cos(3 * t - 0.5),
            -11 * sin(t * 3.1) + 14 * swing,
            -arm[2] * 0.67 + 7 * sin(4 * t + s - 0.7),
        )
        hip = (
            key(
                t,
                [
                    (0, -19, 15, 11),
                    (6.92, -9, 6, -7),
                    (8.7, -23, 14, -8),
                    (9.42, -35, 19, -5),
                    (10.45, -56, 24, 6),
                    (11.34, -37, 16, -8),
                    (12.5, -31, 14, -7),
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
                    (9.39, -18, -17, -15),
                    (10.39, 14, -21, -23),
                    (11.36, -5, -9, -20),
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
                    (9.42, 41, 0, 5),
                    (10.49, 76 if s < 0 else 62, 0, 3),
                    (11.3, 59 if s > 0 else 10, 0, 1),
                    (13.6, 13, 0, 0),
                ],
            ),
        )
        pose("Ankle" + sh, 25 + 10 * sin(3 * t), s * 13, 0)
        pose(
            "Bow" + sh,
            5 + 11 * sin(4 * t + s),
            7 * sin(4 * t + s),
            s * (10 + 10 * sin(3 * t) + 21 * exp(-(((t - 10) / 0.66) ** 2))),
        )
    amt = key(
        t,
        [
            (0, 0.025),
            (6.97, 0.028),
            (7.55, 0.16),
            (7.93, 1.03),
            (8.36, 1),
            (9.13, 0.94),
            (9.7, 0.15),
            (10.36, 0.27),
            (10.87, 1),
            (13, 1),
        ],
    )[0]
    for j in range(16):
        pose("Rib%02d" % j, 0, 0, (j - 7.5) * 8.88 * amt)
    pose("Solstice", 7 * sin(t * 5), 0, -9 + 10 * sin(t * 4))
    for j in range(10):
        s = -1 if j % 2 else 1
        kick = exp(-(((t - 10.08) / 0.62) ** 2))
        pose(
            "Hem" + str(j),
            -14 if j < 2 else 9 + 8 * sin(4 * t + j),
            -9 - kick * 32 + 5 * sin(3 * t - j),
            s * (6 + 5 * sin(t * 5 - j * 0.6) + kick * 22),
        )
    for j in range(4):
        swing = exp(-(((t - 10.20 - j * 0.12) / 0.6) ** 2))
        pose(
            "Silk" + str(j),
            5 * sin(t * 3 - j),
            12 * sin(t * 3.1 - j) + swing * 23,
            10 * sin(t * 3.7 - j * 1.2) + swing * 7,
        )
rig.animation_data.action.name = "Starlit"
sc.frame_set(341)
ctx.view_layer.update()
from mathutils import Vector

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
bpy.ops.wm.save_as_mainfile(filepath=str(D / "Haryeon.blend"))
bpy.ops.export_scene.gltf(
    filepath=str(A / "dancer.glb"),
    export_format="GLB",
    export_animations=True,
    export_force_sampling=True,
    export_frame_step=2,
    export_skins=True,
    export_animation_mode="ACTIONS",
    export_materials="EXPORT",
    export_yup=True,
    export_cameras=False,
)
with open(A / "dancer.glb", "rb") as fd:
    fd.seek(12)
    n = struct.unpack("<I", fd.read(4))[0]
    fd.read(4)
    d = json.loads(fd.read(n))
print(
    "CLIPS",
    [(a["name"], len(a["channels"])) for a in d["animations"]],
    len(d["skins"][0]["joints"]),
    len(d["materials"]),
    len(d["meshes"]),
)
