# Blender model and Haeon mesh bake. Coordinates in metres, +Z south, +Y up.
from pathlib import Path
import sys, os

os.chdir(Path(__file__).resolve().parent)
sys.path.insert(0, os.getcwd())
from model import *

try:
    import bpy
except ImportError:
    bpy = None
rng = random.Random(4375)
b = Geo()
angle = 0
baseY = 0.99


def coord(x, z):
    return x, z


def cube(x, y, z, w, h, d, c, m=0, rotation=0, solid=False):
    X, Z = coord(x, z)
    b.box(X, y + baseY, Z, w, h, d, c, m, angle + rotation, solid)


def panel(x, y, z, w, h, c, k):
    pts = []
    for a, d in [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]:
        u, v = coord(x + a, z)
        pts.append((u, y + d + baseY, v))
    b.face(pts, c, k, [(0, 1), (1, 1), (1, 0), (0, 0)])


cream = (211, 201, 178)
white = (232, 230, 218)
brick = (171, 110, 78)
granite = (165, 157, 142)
teal = (62, 109, 105)
rail = (98, 109, 110)
glass = (63, 91, 103)
dark = (44, 53, 55)


def wing(x, z, w, d, count, r, col, roof, panels=True):
    top = count * 3.56 + 0.5
    cube(x, top / 2 - 0.25, z, w, top + 0.5, d, col, 1, solid=True)
    cube(x, 0.38, z, w + 0.18, 0.85, d + 0.15, granite, 2)
    cube(x, top + 0.06, z, w + 0.65, 0.3, d + 0.23 if w == 83 else d + 0.7, cream, 2)
    cube(x, top + 0.245, z, w - 0.28, 0.13, d - 0.22, roof, 2)
    for s in [-1, 1]:
        zz = z + s * d / 2
        if s == 1 and w == 83:
            continue
        cube(x, top + 0.47, zz, w, 0.66, 0.19, white, 2)
        cube(x, top + 0.83, zz, w + 0.2, 0.12, 0.27, rail)
        cube(x + s * w * 0.5, top + 0.49, z, 0.18, 0.63, d, cream)
        for f in range(count):
            mid = f * 3.56 + 2.25
            cube(
                x,
                mid + 1.24,
                zz + s * 0.17,
                w + 0.2,
                0.32,
                0.52,
                white if s > 0 else cream,
            )
            cube(x, mid - 1.08, zz + s * 0.095, w, 0.12, 0.29, granite)
            for j in range(r):
                unit = w / r
                xx = x + (j - (r - 1) * 0.5) * unit
                width = unit * 0.827
                cube(xx, mid, zz + 0.055 * s, width, 2.02, 0.135, dark)
                cube(
                    xx,
                    mid,
                    zz + 0.131 * s,
                    width - 0.13,
                    1.9,
                    0.045,
                    shade(glass, rng.uniform(0.83, 1.4)),
                    3,
                )
                for a in [-0.25, 0, 0.25]:
                    cube(xx + width * a, mid, zz + 0.167 * s, 0.051, 1.95, 0.045, white)
                cube(xx, mid + 0.48, zz + 0.17 * s, width, 0.064, 0.04, white)
                if rng.random() < 0.36:
                    cube(
                        xx,
                        mid + 0.78,
                        zz + 0.19 * s,
                        width - 0.1,
                        0.284,
                        0.025,
                        (173, 174, 151),
                    )
                if j % 3 == 0:
                    cube(
                        xx - unit * 0.5, mid - 0.2, zz + 0.11 * s, 0.2, 3.5, 0.28, cream
                    )
        for j in range(4):
            xx = x + w * (j / 3 - 0.5)
            cube(xx, top / 2, zz + 0.22 * s, 0.12, top, 0.13, rail)
    if panels:
        for a in [-0.265, 0.24]:
            for row in [-1, 1]:
                ww = w * 0.335
                xx = x + a * w
                zz = z + row * 1.78
                cube(xx, top + 0.59, zz, ww, 0.6, 3.35, dark)
                cube(xx, top + 0.91, zz, ww, 0.085, 3.33, (31, 51, 68), 4)
    for n in range(6):
        xx = x + (n - 2.5) * 1.52
        zz = z - d * 0.5 + 1.3
        cube(xx, top + 0.65, zz, 1.28, 0.77, 0.88, (190, 192, 183))
        cube(xx, top + 1.05, zz, 1, 0.065, 0.69, (75, 83, 81), 5)
    for side in [-1, 1]:
        xx = x + side * (w * 0.5 - 3.3)
        cube(xx, top + 0.93, z - 1.22, 5.44, 1.55, 4.9, cream, 2)
        cube(xx, top + 1.81, z - 1.22, 5.8, 0.22, 5.3, roof, 2)


# Layout based on public street photography (Sep 2024), measured proportions are approximate.
def sheet(x, y, z, w, d, dy, color, k):
    pts = []
    for u, v in [(-1, 1), (1, 1), (1, -1), (-1, -1)]:
        X, Z = coord(x + u * w / 2, z + v * d / 2)
        pts.append((X, y + baseY - v * dy / 2, Z))
    b.face(pts, color, k, [(0, 0), (w, 0), (w, d), (0, d)])


def sidewindow(x, y, z, w, h):
    cube(x, y, z, 0.11, h, w, dark)
    cube(x + 0.062, y, z, 0.08, h - 0.07, w - 0.07, (87, 118, 139), 3)
    for i in range(5):
        cube(x + 0.12, y, z + w * (i / 4 - 0.5), 0.08, h, 0.067, white)
    for v in [0.5, 0.24, -0.5]:
        cube(x + 0.12, y + h * v, z, 0.09, 0.071, w, white)


tile = (194, 131, 99)
limestone = (171, 179, 178)
alum = (219, 227, 226)
# Four storeys, long white cornices, west end wall and projected central bay.
wing(0, 0, 83, 14.6, 4, 18, tile, (162, 158, 149), False)
wing(-8, -32.5, 80, 12, 4, 18, (231, 225, 202), (63, 126, 109), False)
baseY = 1.53
wing(-75, -15, 35, 12, 2, 7, (221, 182, 127), (60, 120, 117), False)
baseY = 1.22
wing(-12, -48, 40, 8.5, 2, 8, (185, 164, 146), (73, 122, 118), False)
baseY = 0.99
yellow = (241, 194, 29)
blue = (78, 148, 201)
cube(29, 7.48, -32.5, 14, 12.5, 12.96, yellow, 2)
for s in [-1, 1]:
    cube(29, 7.33, -32.5 + s * 6.6, 15, 14.7, 0.18, yellow)
    for i in range(4):
        for j in range(2):
            xx = 25.65 + 6.5 * j
            y = 2.27 + 3.56 * i
            zz = -32.5 + s * 6.8
            cube(xx, y, zz, 5.16, 1.91, 0.32, (61, 81, 89), 3)
            for n in range(6):
                cube(xx - 2.55 + n * 1.02, y, zz + 0.2 * s, 0.087, 2, 0.067, white)
            for dy in [0.94, 0.53, -0.95]:
                cube(xx, y + dy, zz + 0.22 * s, 5.21, 0.094, 0.06, white)
cube(36, 7.35, -32.5, 1.27, 14.76, 13.4, yellow, solid=True)
cube(36.67, 7.02, -32.5, 0.09, 13, 10.1, blue, 2)
cube(29.6, 14.98, -32.5, 15.5, 0.6, 14, white, 2)
cube(29.5, 15.92, -32.5, 15, 1.3, 13.3, rail, 7)
cube(18, 7.43, -42, 9, 15, 7.5, blue, 2, solid=True)
cube(18, 15.17, -42, 9.6, 0.55, 7.85, white)
# Front wing stairwell and brick gable.
cube(-39.11, 8.29, 7.67, 5.43, 16.7, 1.04, (171, 83, 56), 1, solid=True)
for x in [-41.86, -36.38]:
    cube(x, 8.21, 8.29, 0.16, 16.48, 0.25, cream)
cube(-39.11, 16.67, 7.68, 5.72, 0.17, 1.33, limestone)
cube(41.62, 8, -0.9, 0.48, 16, 13.9, tile, 1)
for f in range(4):
    sidewindow(41.87, 2.35 + f * 3.56, -0.1, 3.32, 1.61)
    sidewindow(41.87, 2.1 + f * 3.56, -5.43, 2.88, 3.56)
    cube(41.92, 0.88 + f * 3.56, 0.12, 0.08, 0.115, 10.1, cream)
cube(41.99, 7.54, -2.44, 0.119, 14.91, 0.148, rail)

# Street elevation measured against the full-width bays of the sports-day photographs.
warm = (206, 152, 114)
stone = (167, 163, 151)
sash = (224, 226, 222)


def window(x, y, z, width, height=1.65, blinds=True):
    cube(x, y, z, width + 0.15, height + 0.13, 0.135, (59, 62, 62))
    for n in range(4):
        a = x + (n - 1.5) * width / 4
        tint = shade((74, 92, 101), rng.uniform(0.66, 1.26))
        cube(a, y, z + 0.081, width / 4 - 0.038, height, 0.062, tint, 3)
    # Thin aluminium profiles, inset dark reveals, sill and transoms
    for n in range(5):
        a = x + (n - 2) * width / 4
        cube(
            a,
            y,
            z + 0.132,
            0.085 if n in (0, 4) else 0.056,
            height + 0.073,
            0.088,
            sash,
        )
    for dy in [-height / 2, height / 2, 0.27]:
        cube(x, y + dy, z + 0.132, width + 0.12, 0.065, 0.098, sash)
    cube(
        x,
        y - height / 2 - 0.077,
        z + 0.14,
        width + 0.29,
        0.093,
        0.298,
        (202, 199, 182),
        2,
    )
    if blinds and rng.random() < 0.49:
        end = rng.uniform(0.074, 0.48)
        cube(
            x,
            y + height / 2 - end * 0.5,
            z + 0.117,
            width - 0.12,
            end,
            0.012,
            (148, 154, 151),
        )
    if rng.random() < 0.52:
        cube(x + 0.08, y - 0.22, z + 0.193, 0.046, 0.217, 0.045, white)


# Deep cream band behind the ground-floor openings.
cube(2.5, 1.81, 7.355, 77.88, 3.53, 0.175, (202, 198, 181), 2)
cube(2.5, 3.66, 7.582, 77.91, 0.32, 0.88, white)
for j in range(14):
    x = -33.83 + j * 4.58 if j < 4 else -8.22 + (j - 4) * 5.21
    wid = 3.74 if j < 4 else 4.09
    for i in range(4):
        if i < 2 and 0.1 < x < 16.4:
            continue
        y = 2.22 + i * 3.53
        window(x, y, 7.511 if i == 0 else 7.371, wid, 1.61 if i else 1.92)
        if i > 0 and not (i == 3 and -10 < x < 10):
            for dx in [-0.325, 0.325]:
                cube(x + dx, y + 1.55, 7.399, 0.205, 0.206, 0.19, (186, 172, 143))
                cube(x + dx, y + 1.55, 7.518, 0.162, 0.158, 0.077, (103, 95, 84))
                for k in range(3):
                    cube(x + dx, y + 1.49 + 0.05 * k, 7.57, 0.167, 0.013, 0.026, cream)
for j in range(4):
    y = j * 3.53 + 3.19
    cube(2.6, y, 7.39, 77.8, 0.189, 0.245, (223, 220, 209), 2)
    cube(2.6, y - 1.97, 7.355, 77.8, 0.17, 0.173, (210, 203, 190), 2)
# Parapet, end joints and rainwater pipes
cube(2.5, 14.56, 7.357, 77.92, 1.41, 0.26, tile, 1)
cube(2.5, 15.32, 7.378, 78.12, 0.17, 0.36, (134, 135, 127))
for xx in [-36.15, -18.06, 1.99, 22.91, 41.09]:
    cube(xx, 7.06, 7.57, 0.112, 13.89, 0.12, rail)
    for y in range(1, 15, 3):
        cube(xx, y, 7.65, 0.172, 0.047, 0.092, sash)
# Clock, school emblem and square openings in the crown
cx = -15.1
cube(cx, 7.98, 7.27, 10.19, 15.96, 2.11, (171, 176, 172), 2, solid=True)
for i in range(4):
    for s in [-1, 1]:
        window(cx + s * 2.49, 2.21 + i * 3.53, 8.367, 3.65, 1.42, False)
        if i < 3:
            for u in [-0.31, 0.31]:
                cube(
                    cx + s * 2.49 + u,
                    3.91 + i * 3.53,
                    8.44,
                    0.125,
                    0.159,
                    0.19,
                    granite,
                )
cube(cx, 15.09, 8.42, 10.26, 1.52, 0.26, (157, 161, 158), 2)
cube(cx, 16.95, 3.31, 9.73, 2.38, 1.3, (133, 141, 139), 2)
for xx in [-19.91, -15.12, -10.23]:
    cube(xx, 17.14, 8.14, 0.58, 2.77, 0.72, limestone, 2)
cube(cx, 18.61, 7.03, 10.37, 0.51, 3.31, (170, 174, 167), 2)
cube(cx, 18.99, 7.06, 10.56, 0.108, 3.47, rail)
cube(-4.98, 17.99, 7.4, 29.74, 0.57, 2.54, (203, 196, 160), 2)
for j in range(26):
    cube(-19.43 + 1.15 * j, 17.99, 8.684, 0.019, 0.573, 0.048, (116, 111, 92))
for x in [-4.73, 5.52]:
    cube(x, 16.44, 6.91, 0.58, 2.98, 0.62, (184, 171, 128), 2)
cube(-4.3, 15.66, 1.67, 8.91, 2.89, 6.78, tile, 1, solid=True)
cube(-4.3, 17.19, 1.67, 9.41, 0.21, 7.37, cream)
window(-4.21, 16.01, 5.093, 3.1, 1.19, False)


# Clock and medallion have distinct blue and golden rims.
def disc(x, y, z, r, d, tone):
    for i in range(40):
        a = i * pi / 20
        b0 = (i + 1) * pi / 20
        p = [
            (x + r * cos(e), y + baseY + r * sin(e), z + u)
            for e, u in [(a, -d), (b0, -d), (b0, 0), (a, 0)]
        ]
        b.face(p, tone, 0, [(0, 0), (1, 0), (1, 1), (0, 1)])
        b.face([(x, y + baseY, z), p[3], p[2]], tone, 0, [(0, 0), (0, 1), (1, 0)])


for y, k in [(11.22, 9), (15.17, 14)]:
    disc(cx, y, 8.83, 0.863, 0.465, (42, 68, 94) if k == 9 else (179, 143, 72))
    panel(cx, y, 8.845, 1.72, 1.72, white, k)
# Individual relief letters rendered over the brick parapet
panel(-0.53, 14.65, 7.668, 18.44, 1.245, white, 8)
for x, w in [(-26.87, 15.04), (23.52, 30.12)]:
    for j in range(round(w / 2) + 1):
        xx = x - w / 2 + w * j / round(w / 2)
        for z, ht in [(-3.05, 2.64), (3.05, 0.81)]:
            cube(xx, 14.97 + ht / 2, z, 0.085, ht, 0.11, rail)
        sheet(xx, 16.74, 0, 0.088, 7, 1.95, alum, 0)
    for z in [-3.22, 0, 3.22]:
        cube(x, 16.63 - z * 0.279, z, w, 0.13, 0.14, rail)
    sheet(x, 16.71, 0, w, 7, 1.95, (35, 55, 77), 4)

# Two-storey gallery with terracotta piers and a recessed entrance.
red = (157, 65, 48)
cube(6.67, 3.77, 8.19, 15.91, 7.49, 1.72, (73, 71, 69), solid=True)
for y in [1.95, 5.47]:
    for x in [1.64, 6.68, 11.72]:
        cube(x, y, 9.096, 4.83, 2.89, 0.15, (42, 53, 56), 3)
        for j in range(6):
            cube(x - 2.39 + j * 0.953, y, 9.221, 0.051, 2.96, 0.081, alum)
        for dy in [0.86, -1.44, 1.44]:
            cube(x, y + dy, 9.223, 4.92, 0.066, 0.091, alum)
        for dx in [-0.116, 0.116]:
            cube(x + dx, y - 0.26, 9.285, 0.04, 0.52, 0.071, white)
for x in [-0.98, 4.05, 9.1, 14.17]:
    cube(x, 3.99, 10.22, 0.63, 7.95, 2.71, red, 1)
    cube(x, 8.07, 10.22, 0.72, 0.2, 2.89, granite, 2)
cube(6.64, 3.92, 10.24, 15.66, 0.419, 2.94, (199, 188, 164), 2)
cube(6.64, 7.39, 10.16, 15.66, 0.41, 2.81, limestone, 2)
for j in range(39):
    cube(-1.04 + 0.403 * j, 7.94, 11.45, 0.029, 0.87, 0.034, dark)
for y in [7.69, 7.82, 8.3, 8.41]:
    cube(6.62, y, 11.45, 15.5, 0.04, 0.052, dark)
for step in range(4):
    cube(
        6.64,
        0.07 + step * 0.114,
        12.4 - step * 0.36,
        15.62,
        0.155,
        1.49,
        (164, 158, 143),
        2,
    )
for y in [4.77, 5.72, 6.46]:
    cube(6.69, y, 11.45, 15.2, 0.052, 0.057, rail)
cube(6.64, 3.45, 12.11, 17.34, 0.298, 3.62, (206, 203, 185), 2, solid=True)
for x in [-1.35, 14.63]:
    cube(x, 1.85, 13.33, 0.37, 3.72, 0.432, (181, 176, 160), 2)
    cube(x, 0.38, 13.33, 0.57, 0.77, 0.611, (139, 134, 123), 2)
cube(-32, 5.48, -16, 3.7, 10.64, 19, white, 2, solid=True)
# Curved polycarbonate roof on the east side.
for k in range(16):
    u = k / 8 - 1
    v = (k + 1) / 8 - 1
    y0 = 3.03 + 0.85 * (1 - u * u)
    y1 = 3.03 + 0.85 * (1 - v * v)
    sheet(
        39,
        (y0 + y1) / 2,
        -16 + 1.8 * (u + v) / 2,
        9.1,
        1.8 / 8,
        y0 - y1,
        (60, 182, 197),
        5,
    )
    for xx in [-4.5, -2.25, 0, 2.25, 4.5]:
        sheet(
            39 + xx,
            (y0 + y1) / 2 + 0.025,
            -16 + 1.8 * (u + v) / 2,
            0.064,
            1.8 / 8,
            y0 - y1,
            rail,
            0,
        )
for xx in [34.5, 39, 43.5]:
    for zz in [-17.8, -14.2]:
        cube(xx, 1.51, zz, 0.098, 3.03, 0.098, rail)
from grades import land

baseY = 4.88
# Gym with an arched standing seam roof
gx, gz = -84, 58
cube(gx, 5.3, gz, 24, 10.7, 36, (173, 120, 93), 1, solid=True)
cube(gx, 9, gz, 24.3, 3.8, 36.2, cream)
for j in range(12):
    x = gx - 11 + j * 2
    a = math.cos((x - gx) * 0.12)
    cube(x, 11 + 2 * a, gz, 2.25, 0.46, 37.7, (193, 194, 186), 5)
    cube(x - 1, 11.23 + 2 * a, gz, 0.09, 0.18, 37.7, rail)
for s in [-1, 1]:
    for j in range(11):
        cube(gx + s * 12.23, 8.34, gz - 15 + 3 * j, 0.24, 2.27, 2.45, glass, 3)
        cube(gx + s * 12.32, 5.1, gz - 16.46 + 3 * j, 0.39, 10.2, 0.24, white)

baseY = 0
# West bank, stone steps with landings and tubular handrails
for z in [53, 89]:
    for i in range(31):
        y = i * (4.9 / 30)
        cube(-45 - 0.5 * i, y - 0.116, z, 0.54, 0.254, 4.21, (164, 163, 153), 2)
        for s in [-1, 1]:
            cube(-45 - 0.5 * i, y + 0.021, z + 2.03 * s, 0.54, 0.201, 0.18, granite, 2)
            if i % 3 == 0:
                cube(-45 - 0.5 * i, y + 0.57, z + s * 1.82, 0.062, 1.04, 0.062, rail)
            for dy in [0.61, 1.072]:
                sheet(-45 - 0.5 * i, y + dy, z + s * 1.82, 0.51, 0.063, 0, rail, 0)
for z in [53, 89]:
    for s in [-1, 1]:
        for i in range(2):
            y = 0.61 + i * 0.46
            a = (-45, y, z + s * 1.82)
            e = (-60, y + 4.9, z + s * 1.82)
            pts = [
                (x, h + dy, z0)
                for (x, h, z0), dy in [(a, -0.03), (e, -0.03), (e, 0.03), (a, 0.03)]
            ]
            b.face(pts, (173, 174, 171), 0, [(0, 0), (1, 0), (1, 1), (0, 1)])
# The small football pitch runs across the yard. Blue padded stanchions at both ends.
for s in [-1, 1]:
    x = 31.22 * s
    for side in [-1, 1]:
        z = 81 + side * 3.38
        cube(x, 1.195, z, 0.108, 2.39, 0.108, white)
        cube(x, 0.867, z, 0.237, 1.74, 0.235, (31, 62, 121))
        cube(x + s * 1.02, 1, z, 0.048, 2, 0.05, white)
        cube(x + s * 0.68, 0.025, z, 1.58, 0.09, 0.092, white)
        cube(x + s * 0.6, 1.12, z, 1.28, 2.2, 0.016, (214, 219, 200), 7)
        p = [
            (x, 2.36, z),
            (x + 0.085 * s, 2.36, z),
            (x + 1.23 * s, 0.06, z),
            (x + 1.15 * s, 0.06, z),
        ]
        b.face(p, white, 0, [(0, 0), (0, 1), (1, 1), (1, 0)])
    cube(x, 2.389, 81, 0.13, 0.112, 6.89, white)
    cube(x + 1.22 * s, 1.13, 81, 0.017, 2.26, 6.68, (199, 211, 211), 7)
    cube(x + 0.6 * s, 2.29, 81, 1.22, 0.017, 6.71, (190, 196, 189), 7)
    for z in range(39, 125, 3):
        if s < 0:
            continue
        h = land(40 * s, z)
        cube(40 * s, h + 1, z, 0.086, 2.07, 0.086, (96, 148, 76))
        cube(40 * s, h + 0.996, z + 1.5, 0.025, 1.97, 3.02, (128, 178, 107), 7)
        cube(40 * s, h + 2, z + 1.5, 0.053, 0.06, 3.02, (90, 148, 80))
# Assembly platform. Dark metal canopy, cream risers, flanking stairs.
for j in range(7):
    for s in [-1, 1]:
        cube(
            -5 + s * 4.17,
            0.076 + j * 0.154,
            31.58 - j * 0.372,
            2.9,
            0.17 + j * 0.308,
            0.43,
            (198, 189, 174),
            2,
        )
cube(-5, 1.35, 27.21, 11.79, 0.64, 3.63, (201, 197, 181), 2, solid=True)
cube(-5, 0.8, 28.68, 5.65, 1.51, 0.49, (126, 116, 104), 2)
for s in [-1, 1]:
    cube(-5 + 5.37 * s, 3.36, 27.35, 0.21, 4.17, 0.32, (67, 76, 75))
    cube(-5 + 5.89 * s, 0.87, 29.43, 0.27, 1.74, 4.69, (204, 199, 183), 2)
    cube(-5 + 3.02 * s, 3.36, 25.76, 0.16, 4.15, 0.18, rail)
for i in range(25):
    cube(-10.83 + 0.49 * i, 1.53, 29.046, 0.024, 0.212, 0.032, granite)
cube(-5, 5.38, 27.34, 13.47, 0.315, 4.86, (45, 56, 59), 5)
cube(-5, 5.58, 27.34, 13.52, 0.11, 4.91, (91, 100, 100), 5)
cube(-5, 5.144, 29.72, 13.47, 0.16, 0.12, (54, 61, 62))
for i in range(10):
    cube(-10.94 + i * 1.32, 5.118, 27.4, 0.085, 0.21, 4.35, dark)
for i in range(3):
    cube(-22 + i * 2.7, 6.79, 24, 0.095, 12.65, 0.095, white)
    cube(-22 + i * 2.7, 1.14, 24, 0.525, 0.72, 0.54, granite, 2)
baseY = 0.98
# Green perimeter fence, two-tone courses of the retaining wall and entrance walk
pine = (92, 151, 79)
for aa, bb in [
    ((46, 4), (42, -39)),
    ((42, -39), (19, -60)),
    ((19, -60), (-86, -60)),
    ((-30, 161), (48, 161)),
]:
    x, z = [(a + b0) / 2 for a, b0 in zip(aa, bb)]
    baseY = (0.95 if x > 37 else -0.11 if z > 100 else 0.89) - 2.66
    t = math.atan2(bb[1] - aa[1], bb[0] - aa[0])
    w = math.dist(aa, bb)
    cube(x, 0.52, z, w, 1.1, 0.62, (151, 151, 144), 2, t, True)
    cube(x, 1.79, z, w, 1.68, 0.45, (163, 160, 151), 12, t)
    cube(x, 2.09, z, w, 0.33, 0.49, (160, 82, 82), 12, t)
    cube(x, 2.66, z, w, 0.126, 0.54, (107, 108, 103), 0, t)
    cube(x, 3.54, z, w, 1.7, 0.042, pine, 7, t)
    for j in range(int(w / 2.22) + 1):
        d = -0.5 * w + j * w / int(w / 2.22)
        cube(x + d * cos(t), 3.58, z + d * sin(t), 0.08, 1.8, 0.08, pine, 0, t)
    if aa == (46, 4):
        for i in range(10):
            u = 4.4 + i * 3.8
            X = aa[0] + u * cos(t)
            Z = aa[1] + u * sin(t)
            cube(
                X - 0.27 * sin(t),
                1.51,
                Z + 0.27 * cos(t),
                1.62,
                0.83,
                0.068,
                [(139, 213, 224), (233, 224, 171), (197, 226, 226)][i % 3],
                13,
                t,
            )
    for u in [2.83, 4.31]:
        cube(x, u, z, w, 0.046, 0.05, pine, 0, t)
# Schoolyard benches and a raised viewing platform
baseY = 0.98
for xx in [-35, -28, -21, -13, 22, 29, 36]:
    for i in range(4):
        cube(xx, 0.56, 17.4 + i * 0.16, 3.6, 0.085, 0.138, (135, 78, 49))
    for j in [-1, 1]:
        cube(xx + j * 1.38, 0.27, 17.65, 0.12, 0.51, 0.67, rail)
    cube(xx, 0.9, 17.33, 3.53, 0.42, 0.09, (141, 88, 54))

baseY = 0
# Turquoise court at the south end
for s in [-1, 1]:
    x = 4 + 14 * s
    cube(x, 1.66, 144, 0.18, 3.28, 0.2, teal)
    cube(x - s * 0.63, 3.32, 144, 1.4, 0.112, 0.117, rail)
    cube(x - s * 1.33, 3.39, 144, 0.09, 1.15, 1.85, white)
    for i in range(16):
        a = i * pi / 8
        cube(
            x - s * 1.66 + 0.235 * cos(a),
            3.045,
            144 + 0.235 * sin(a),
            0.056,
            0.038,
            0.113,
            (206, 73, 30),
            0,
            a,
        )
for i in range(16):
    cube(-29 + 4 * i, 0.31, 135, 0.12, 0.66, 0.12, white)

# Sloping approach, entrance wall, two granite piers, plaque and side walk
for s in [-1, 1]:
    x = -36.5 + 5.26 * s
    z = 158.4
    cube(x, 1.31, z, 1.36, 2.93, 1.36, (167, 158, 146), 2, solid=True)
    cube(x, 2.88, z, 1.58, 0.22, 1.59, (123, 118, 111), 2)
    cube(x, 0.32, z, 1.63, 0.62, 1.64, (110, 106, 103), 2)
    cube(x, 1.61, z + 0.69, 0.59, 1.55, 0.063, (75, 68, 55))
    cube(x, 2.53, z, 1.49, 0.088, 1.51, cream)
    for j in range(13):
        xx = x + s * (0.84 + j * 0.136)
        cube(xx, 0.92, z, 0.074, 1.74, 0.077, rail)
    for y in [1.64, 0.45]:
        cube(x + s * 1.67, y, z, 1.72, 0.09, 0.081, rail)
    for i in range(28):
        zz = 159 + i * 0.803
        cube(x, land(x, zz) + 0.062, zz, 0.18, 0.14, 0.81, granite, 2)
for i in range(3):
    x = -69 - 7 * i
    z = 14
    baseY = land(x, z)
    for s in [-1, 1]:
        for e in [-1, 1]:
            cube(x + s * 1.23, 1.63, z + e * 1.2, 0.15, 3.3, 0.15, teal)
    cube(x, 1.21, z, 2.58, 0.21, 2.51, (211, 159, 98))
    cube(
        x, 3.06, z, 3.07, 0.65, 3.01, [(190, 74, 47), (79, 120, 128), (218, 158, 51)][i]
    )
baseY = 0


def branch(a, end, r0, r1):
    direction = np.asarray(end) - a
    right = np.cross(direction, [0, 0, 1])
    right /= np.linalg.norm(right)
    up = np.cross(right, direction)
    up /= np.linalg.norm(up)

    def ring(pt, r, i):
        x, y, z = np.array(pt) + r * (cos(i * pi / 3) * right + sin(i * pi / 3) * up)
        X, Z = coord(x, z)
        return X, y, Z

    for j in range(6):
        b.face(
            [
                ring(a, r0, j),
                ring(end, r1, j),
                ring(end, r1, j + 1),
                ring(a, r0, j + 1),
            ],
            (87, 71, 52),
            2,
            [(0, 0), (0, 1), (1, 1), (1, 0)],
        )


def pineTree(x, z, ht):
    t = rng.uniform(0, 6.28)
    tilt = rng.uniform(-0.11, 0.11)

    def trunk(p):
        return np.array(
            [
                x + ht * tilt * p + 0.15 * sin(p * 7),
                land(x, z) + p * ht - 0.12,
                z + 0.34 * cos(p * 5 + t),
            ]
        )

    for i in range(7):
        branch(
            trunk(i / 8),
            trunk((i + 1) / 8),
            0.025 * ht * (1.0 - i / 8),
            0.025 * ht * (1.0 - (i + 1) / 8),
        )
    for i in range(36):
        h = 0.31 + 0.545 * i / 36
        a = i * 2.39996 + t + rng.uniform(-0.32, 0.32)
        spread = ht * (1.03 - h) ** 0.63 * rng.uniform(0.204, 0.437)
        base = trunk(h)
        q = base + [cos(a) * spread, ht * rng.uniform(0.076, 0.18), sin(a) * spread]
        elbow = 0.62 * q + 0.38 * base - [0, 0.18, 0]
        branch(base, elbow, ht * 0.008, 0.029)
        branch(elbow, q, 0.028, 0.013)
        tint = shade((203, 241, 202), rng.uniform(0.78, 1.08) * (h * 0.45 + 0.82))
        for j in range(4):
            size = ht * rng.uniform(0.265, 0.412)
            r = a + 1.57 * j + 0.44
            sl = rng.uniform(-0.86, 0.86)
            pts = []
            uv = []
            for u, v in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]:
                X, Y, Z = q + size * np.array(
                    [
                        cos(r) * u - sin(r) * sl * v,
                        v * 0.39 * cos(sl),
                        sin(r) * u + cos(r) * sl * v,
                    ]
                )
                X, Z = coord(X, Z)
                pts.append((X, Y, Z))
                uv.append((0.755 + u * 0.435, 0.763 - v * 0.43))
            b.face(pts, tint, 22, uv)


for x in [-38, -32, -25, -20, 4, 11, 20, 29, 36]:
    pineTree(x, 24.92, rng.uniform(5.65, 7.65))
for x in [-32, -23, 19, 26, 35]:
    pineTree(x, 14.8, rng.uniform(4.3, 6.71))
for i in range(9):
    pineTree(-54 - rng.uniform(-5, 7), 32 + 8.5 * i, rng.uniform(7, 11))


# Border planting and cut hedges leave the stairs and two paths clear.
def hedge(x, z, span, hue, ht):
    for i in range(max(3, int(span * 2.8))):
        xx = x + rng.uniform(-span * 0.5, span * 0.5)
        zz = z + rng.uniform(-0.29, 0.29)
        y = land(xx, zz)
        for a in range(3):
            angle = rng.uniform(0.0, math.pi)
            w = rng.uniform(1.25, 2.3)
            h = ht * rng.uniform(0.87, 1.17)
            pts = []
            uv = []
            for u, v in [(-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 1)]:
                pts.append(
                    (
                        xx + u * w * cos(angle),
                        float(y - 0.18 + h * v),
                        zz + u * w * sin(angle),
                    )
                )
                uv.append((0.75 + u * 0.41, 0.93 - v * 0.385))
            b.face(pts, shade(hue, rng.uniform(0.9, 1.13)), 22, uv)


for x in [-34, -21, 20, 31]:
    hedge(x, 18.8, 8, (248, 223, 151), 1.12)
    hedge(x, 26.82, 6, (193, 216, 176), 0.87)
for zz in [46, 60, 73, 81, 97]:
    for x in [-49, -53, -58]:
        hedge(x, zz, 3.9, (203, 213, 141), 1.05)
for zz in [31, 40, 51, 65, 88, 101, 110, 127]:
    hedge(40.5, zz, 2.8, (200, 228, 176), 1.53)
# Sprinkler drains, painted edging, terrace paving strips.
for i in range(22):
    x = -37 + i * 3.57
    cube(x, 0.074, 31.96, 3.54, 0.088, 0.187, (123, 123, 118), 2)
    for j in range(11):
        cube(x - 1.58 + j * 0.317, 0.122, 31.96, 0.18, 0.013, 0.111, (62, 69, 71))
for s in [-1, 1]:
    for zz in [43, 77, 113]:
        x = 39.39 * s
        cube(x, 5.82, zz, 0.112, 11.65, 0.118, (111, 110, 106))
        for k in range(3):
            cube(x, 11.19 + k * 0.22, zz, 0.146, 0.08, 1.38, rail)
            cube(x - s * 0.13, 11.18 + k * 0.224, zz, 0.12, 0.162, 0.78, alum)
for z in [52, 89]:
    for i in range(4):
        cube(-61.9, 4.917, z - 1.85 + i * 1.23, 3.47, 0.096, 1.18, (167, 163, 158), 2)

# Double sided, gently folded flag meshes
for pole, k in [(0, 15), (1, 16), (2, 17)]:
    for i in range(18):

        def flagVertex(t, v):
            return (
                -22 + pole * 2.7 + 1.93 * t,
                12.97 - 1.28 * v - 0.21 * t + (sin(8 * t) * 0.071 + 0.07 * v) * t,
                24 + math.sin(t * 10 + 0.43 * pole) * 0.23 * t,
            )

        p = [(i / 18, 1), ((i + 1) / 18, 1), ((i + 1) / 18, 0), (i / 18, 0)]
        b.face([flagVertex(t, v) for t, v in p], white, k, p)
# Low entrance details on the gallery
baseY = 0.98
for i in range(3):
    x = 1.64 + 5.04 * i
    for j in range(2):
        cube(x - 0.41 + j * 0.82, 1.67, 9.326, 0.071, 0.4, 0.082, (163, 159, 146), 2)
    cube(x, 1.32, 9.312, 4.77, 0.09, 0.036, (170, 174, 168))
    cube(x, 0.622, 9.32, 4.77, 0.178, 0.032, (126, 134, 138))
    cube(x, 3.34, 10.35, 1.05, 0.05, 0.37, (218, 211, 189))
for k in range(17):
    cube(-1.1 + k * 0.964, 0.531, 12.19, 0.028, 0.018, 0.757, (144, 131, 102))
for s in [-1, 1]:
    for i in range(8):
        cube(6.62 + s * 8, 0.43 + i * 0.16, 12.52 - i * 0.06, 0.082, 0.23, 0.072, rail)
baseY = 0
# Sparse clumps and dry blades at the foot of the bank.
bristle = random.Random(338)
for j in range(1330):
    x = -45.25 - 14.5 * bristle.random() ** 1.46
    z = bristle.uniform(40.3, 107.0)
    if min(abs(z - 53), abs(z - 89)) < 2.68:
        continue
    y = float(land(x, z))
    tint = bristle.choice(
        [(83, 111, 46), (108, 128, 63), (139, 143, 74), (72, 96, 46), (144, 134, 76)]
    )
    h = bristle.uniform(0.093, 0.257)
    for t in range(7):
        a = bristle.uniform(0, 6.28)
        l = bristle.uniform(0.036, 0.18)
        u, v = cos(a), sin(a)
        X = x + l * u
        Z = z + l * v
        Y = y - l * u * 0.34 - 0.034
        w = bristle.uniform(0.009, 0.025)
        b.face(
            [
                (X - w * v, Y, Z + w * u),
                (X + w * v, Y, Z - w * u),
                (X + 0.069 * u, Y + h * bristle.uniform(0.64, 1.23), Z + 0.069 * v),
            ],
            tint,
            23,
            [(0, 0), (1, 0), (0.5, 1)],
        )
if bpy:
    exec(Path("finish.py").read_text(encoding="utf-8-sig"))
else:
    b.write("school")
