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
angle = -0.089


def coord(x, z):
    return x * cos(angle) - z * sin(angle) - 6, x * sin(angle) + z * cos(angle) - 3


def cube(x, y, z, w, h, d, c, m=0, rotation=0, solid=False):
    X, Z = coord(x, z)
    b.box(X, y, Z, w, h, d, c, m, angle + rotation, solid)


def panel(x, y, z, w, h, c, k):
    pts = []
    for a, d in [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]:
        u, v = coord(x + a, z)
        pts.append((u, y + d, v))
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
    cube(x, top + 0.06, z, w + 0.65, 0.3, d + 0.7, cream, 2)
    cube(x, top + 0.245, z, w - 0.28, 0.13, d - 0.22, roof, 2)
    for s in [-1, 1]:
        zz = z + s * d / 2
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
        pts.append((X, y - v * dy / 2, Z))
    b.face(pts, color, k, [(0, 0), (w, 0), (w, d), (0, d)])


def sidewindow(x, y, z, w, h):
    cube(x, y, z, 0.11, h, w, dark)
    cube(x + 0.062, y, z, 0.08, h - 0.07, w - 0.07, (87, 118, 139), 3)
    for i in range(5):
        cube(x + 0.12, y, z + w * (i / 4 - 0.5), 0.08, h, 0.067, white)
    for v in [0.5, 0.24, -0.5]:
        cube(x + 0.12, y + h * v, z, 0.09, 0.071, w, white)


tile = (186, 98, 74)
limestone = (171, 179, 178)
alum = (219, 227, 226)
# Four storeys, long white cornices, west end wall and projected central bay.
wing(0, 0, 83, 14.6, 4, 18, tile, (162, 158, 149), False)
wing(-8, -32.5, 80, 12, 4, 18, (231, 225, 202), (63, 126, 109), False)
wing(-75, -15, 35, 12, 2, 7, (221, 182, 127), (60, 120, 117), False)
wing(-12, -48, 40, 8.5, 2, 8, (185, 164, 146), (73, 122, 118), False)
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
# offset grey tower
cube(-10, 10.11, 5.28, 9.62, 20.24, 6.24, limestone, 2, solid=True)
cube(-10, 18.3, 8.81, 9.59, 3.92, 1.02, (156, 165, 161), 2)
cube(-10, 20.37, 5.32, 10.16, 0.24, 6.81, white)
cube(-10, 8.61, 8.69, 9.62, 17.19, 0.61, (164, 175, 177), 2)
for i in range(4):
    y = i * 3.56 + 2.18
    cube(-10, y, 9.027, 8.55, 1.79, 0.11, dark)
    cube(-10, y, 9.12, 8.35, 1.65, 0.12, (80, 111, 126), 3)
    for j in range(9):
        cube(-14.2 + 1.05 * j, y, 9.199, 0.077, 1.72, 0.08, white)
    for dy in [0.34, 0.89, -0.9]:
        cube(-10, y + dy, 9.23, 8.69, 0.09, 0.13, alum)
    cube(-10, y + 1.14, 9.176, 9.66, 0.165, 0.34, white)
# projected roof beam across rooftop deck, dial and paired solar racks
cube(-3.75, 17.75, 6.14, 22.63, 0.24, 6.82, (215, 219, 204))
cube(-3.75, 17.94, 9.51, 22.84, 0.38, 0.19, white)
for x in [-14.52, -5.66, 0.33, 5.84]:
    cube(x, 16.46, 8.06, 0.29, 2.67, 0.41, white)
for j in range(4):
    cube(-3.81, 16.99 + j * 0.148, 9.317, 22.34, 0.063, 0.21, limestone)
cube(-10, 17.2, 9.48, 8.7, 2.53, 0.25, (151, 162, 162), 2)
panel(-10, 17.16, 9.641, 2.41, 2.41, white, 9)
for x, w in [(-24, 17), (25, 30.2)]:
    for j in range(round(w / 2) + 1):
        xx = x - w / 2 + w * j / round(w / 2)
        for z, ht in [(-3.05, 3.1), (3.05, 0.8)]:
            cube(xx, 14.96 + ht / 2, z, 0.085, ht, 0.11, rail)
        sheet(xx, 16.94, 0, 0.088, 7, 2.64, alum, 0)
    for z in [-3.22, 0, 3.22]:
        cube(x, 16.78 - z * 0.378, z, w, 0.13, 0.14, rail)
    sheet(x, 16.87, 0, w, 7, 2.64, (35, 55, 77), 4)
# portico with deep eaves, parapet, doors and stairs
for x in [0, 13.66]:
    cube(x, 2.05, 7.95, 7.85, 3.89, 0.61, (98, 95, 93), 2)
    cube(x, 1.81, 8.31, 6.85, 2.76, 0.14, (47, 68, 67), 3)
    for j in range(7):
        cube(x - 3.39 + 1.13 * j, 1.81, 8.43, 0.07, 2.76, 0.09, alum)
    for j in [-1, 1]:
        cube(x + 0.13 * j, 1.69, 8.51, 0.043, 0.56, 0.06, cream)
    cube(x, 3.76, 9.96, 9.66, 0.39, 5.62, (99, 85, 81), 2, solid=True)
    cube(x, 4.01, 9.96, 9.83, 0.14, 5.81, (201, 198, 189))
    for j in [-4.14, 4.14]:
        cube(x + j, 1.89, 11.68, 0.44, 3.73, 0.52, granite, 2)
    for step in range(4):
        cube(x, 0.08 + step * 0.141, 11.19 - step * 0.4, 9.1, 0.19, 3.86, granite)
cube(13.66, 5.99, 8, 8.66, 4.05, 1.5, tile, 1)
cube(13.66, 6.31, 8.81, 7.29, 2.74, 0.24, (52, 54, 64))
cube(13.66, 5.12, 9, 7.03, 0.08, 0.03, (220, 60, 50))
cube(0, 3.79, 12.91, 8.39, 0.99, 0.23, (232, 228, 215))
panel(0, 3.805, 13.042, 8.27, 0.91, white, 8)
cube(-32, 5.48, -16, 3.7, 10.64, 19, white, 2, solid=True)
# Curved polycarbonate roof on the east side.
for k in range(16):
    u = k / 8 - 1
    v = (k + 1) / 8 - 1
    y0 = 3.03 + 0.85 * (1 - u * u)
    y1 = 3.03 + 0.85 * (1 - v * v)
    sheet(
        41,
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
            41 + xx,
            (y0 + y1) / 2 + 0.025,
            -16 + 1.8 * (u + v) / 2,
            0.064,
            1.8 / 8,
            y0 - y1,
            rail,
            0,
        )
for xx in [36.5, 41, 45.5]:
    for zz in [-17.8, -14.2]:
        cube(xx, 1.51, zz, 0.098, 3.03, 0.098, rail)
# Gym with an arched standing seam roof
gx, gz = -86, 59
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
# Ball field equipment
for s in [-1, 1]:
    z = 81 + 35.5 * s
    for x in [-3, 3]:
        cube(x, 1.08, z, 0.12, 2.16, 0.12, white)
        cube(x, 1.03, z + s * 0.88, 0.06, 2, 1.82, (207, 214, 198), 7)
    cube(0, 2.17, z, 6.11, 0.12, 0.12, white)
    cube(0, 1.03, z + s * 1.75, 6.04, 2, 0.06, cream, 7)
    cube(0, 2.08, z + s * 0.88, 6, 0.045, 1.8, cream, 7)
    for j in range(11):
        cube(-21 + j * 4.2, 3, 81 + s * 50, 0.084, 6, 0.084, teal)
    cube(0, 3.2, 81 + s * 50, 42, 5.81, 0.03, (87, 115, 97), 7)
    for j in range(31):
        cube(s * 42, 1.03, 30 + 3.5 * j, 0.093, 2.08, 0.093, rail)
    cube(s * 42, 1.05, 82, 0.065, 1.98, 106, rail, 7)
    cube(s * 42, 2.10, 82, 0.078, 0.08, 106, white)
# Stands, canopy, flagpole, playground
for j in range(4):
    cube(
        -44.7 - j * 0.8, 0.1 + j * 0.28, 81, 0.85, 0.38 + j * 0.28, 65, (154, 155, 147)
    )
for i in range(8):
    cube(-46, 2.05, 60 + 6 * i, 0.17, 4.1, 0.18, rail)
cube(-46, 4.2, 81, 4, 0.27, 43, (74, 112, 120), 5)
for i in range(3):
    cube(-14 + i * 2.4, 6.1, 14, 0.117, 12.2, 0.117, white)
# Green perimeter fence, two-tone courses of the retaining wall and entrance walk
pine = (92, 151, 79)
for aa, bb in [
    ((46, 4), (39, -39)),
    ((39, -39), (19, -64)),
    ((19, -64), (-86, -61)),
    ((-33, 162), (48, 162)),
]:
    x, z = [(a + b0) / 2 for a, b0 in zip(aa, bb)]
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
for xx in [-35, -28, -21, -13, 22, 29, 36]:
    for i in range(4):
        cube(xx, 0.56, 17.4 + i * 0.16, 3.6, 0.085, 0.138, (135, 78, 49))
    for j in [-1, 1]:
        cube(xx + j * 1.38, 0.27, 17.65, 0.12, 0.51, 0.67, rail)
    cube(xx, 0.9, 17.33, 3.53, 0.42, 0.09, (141, 88, 54))
for i in range(5):
    cube(
        -3,
        0.12 + i * 0.157,
        28 - 0.42 * i,
        13.8 - i * 0.44,
        0.24 + i * 0.15,
        4.13 - i * 0.38,
        granite,
        2,
    )
for i in [-1, 1]:
    cube(-3 + i * 5.38, 2.35, 25.85, 0.31, 4.22, 0.34, alum)
cube(-3, 4.41, 26.8, 12.4, 0.24, 4.76, (107, 128, 124), 5, solid=True)
cube(-3, 4.54, 26.8, 12.55, 0.089, 4.83, white)
# Turquoise court at the south end
for s in [-1, 1]:
    x = -3 + 14 * s
    cube(x, 1.66, 147, 0.18, 3.28, 0.2, teal)
    cube(x - s * 0.63, 3.32, 147, 1.4, 0.112, 0.117, rail)
    cube(x - s * 1.33, 3.39, 147, 0.09, 1.15, 1.85, white)
    for i in range(16):
        a = i * pi / 8
        cube(
            x - s * 1.66 + 0.235 * cos(a),
            3.045,
            147 + 0.235 * sin(a),
            0.056,
            0.038,
            0.113,
            (206, 73, 30),
            0,
            a,
        )
for i in range(16):
    cube(-30 + 4 * i, 0.31, 135, 0.12, 0.66, 0.12, white)
for i in range(4):
    x = -70 - 9 * i
    cube(x, 1.5, 9, 3.18, 2.9, 2.9, (201, 145, 68))
    cube(x, 3.3, 9, 3.7, 0.88, 3.6, [(191, 61, 57), (70, 110, 148)][i % 2])
    for j in [-1, 1]:
        cube(x + 1.95 * j, 1.54, 9, 0.15, 3.1, 0.19, teal)
# Nearby lower secondary campus
wing(-187, 37, 95, 13, 3, 19, (172, 133, 101), (63, 113, 107))
wing(-184, 1, 85, 14, 3, 18, (183, 140, 105), (63, 126, 109))


# Forked pine and deciduous tree silhouettes. Deep clusters are rendered with a cutout material.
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
            [x + ht * tilt * p + 0.15 * sin(p * 7), p * ht, z + 0.34 * cos(p * 5 + t)]
        )

    for i in range(7):
        branch(
            trunk(i / 8),
            trunk((i + 1) / 8),
            0.025 * ht * (1.0 - i / 8),
            0.025 * ht * (1.0 - (i + 1) / 8),
        )
    for i in range(30):
        h = 0.29 + 0.53 * i / 30
        a = i * 2.39996 + t + rng.uniform(-0.32, 0.32)
        spread = ht * (1.03 - h) ** 0.63 * rng.uniform(0.21, 0.47)
        base = trunk(h)
        q = base + [cos(a) * spread, ht * rng.uniform(0.076, 0.18), sin(a) * spread]
        elbow = 0.62 * q + 0.38 * base - [0, 0.18, 0]
        branch(base, elbow, ht * 0.008, 0.029)
        branch(elbow, q, 0.028, 0.013)
        tint = shade((175, 206, 174), rng.uniform(0.78, 1.08) * (h * 0.45 + 0.82))
        for j in range(4):
            size = ht * rng.uniform(0.29, 0.48)
            r = a + 1.57 * j + 0.44
            sl = rng.uniform(-0.97, 0.97)
            pts = []
            uv = []
            for u, v in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]:
                X, Y, Z = q + size * np.array(
                    [
                        cos(r) * u - sin(r) * sl * v,
                        v * 0.35 * cos(sl),
                        sin(r) * u + cos(r) * sl * v,
                    ]
                )
                X, Z = coord(X, Z)
                pts.append((X, Y, Z))
                uv.append(((3.5 + u) * 0.25, 0.398 - v * 0.60))
            b.face(pts, tint, 22, uv)


for x in [-34, -26, -19, -13, 9, 16, 25, 36]:
    pineTree(x, 26.5, rng.uniform(5.45, 7.63))
for x in [-39, -29, -21, -14, 24, 32]:
    pineTree(x, 15, rng.uniform(3.61, 5.24))
if bpy:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("Mansung · Campus")
    mesh.from_pydata([(x, -z, y) for x, y, z in b.pos], [], b.faces)
    mesh.update()
    ob = bpy.data.objects.new("만승초등학교 · 교사와 운동장", mesh)
    bpy.context.collection.objects.link(ob)
    ob["haeon_export"] = True
    ob["haeon_obstacles"] = json.dumps(b.hit)
    mats = {}
    uv = mesh.uv_layers.new(name="Surface")
    for f, (k, c, p) in zip(mesh.polygons, b.attrib):
        if (k, c) not in mats:
            m = bpy.data.materials.new("Haeon_%02d_%02x%02x%02x" % (k, *c))
            m.diffuse_color = [(x / 255) ** 2.2 for x in c] + [1]
            m["surface"] = k
            mats[(k, c)] = len(mesh.materials)
            mesh.materials.append(m)
        f.material_index = mats[(k, c)]
        for i, co in zip(f.loop_indices, p):
            uv.data[i].uv = (co[0], 1 - co[1])
    # Editable reference ground, packed into the project for offline Blender use.
    if (R / "campus.jpg").exists():
        ground = bpy.data.meshes.new("운동장 · 지면")
        ground.from_pydata(
            [(-192, -244, 0), (192, -244, 0), (192, 140, 0), (-192, 140, 0)],
            [],
            [(0, 1, 2, 3)],
        )
        floor = bpy.data.objects.new("광혜원 · 지면", ground)
        bpy.context.collection.objects.link(floor)
        for loop, co in zip(
            ground.uv_layers.new(name="UVMap").data, [(0, 0), (1, 0), (1, 1), (0, 1)]
        ):
            loop.uv = co
        mat = bpy.data.materials.new("운동장")
        mat.use_nodes = True
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str((R / "campus.jpg").resolve()))
        tex.image.pack()
        tex.image.filepath = "//campus.jpg"
        mat.node_tree.links.new(
            tex.outputs["Color"],
            mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"],
        )
        ground.materials.append(mat)
        for material in mesh.materials:
            if material["surface"] in (8, 9):
                asset = "signage.png" if material["surface"] == 8 else "clockface.png"
                material.use_nodes = True
                graph = material.node_tree
                sign = graph.nodes.new("ShaderNodeTexImage")
                sign.image = bpy.data.images.load(str((R / asset).resolve()))
                sign.image.pack()
                graph.links.new(
                    sign.outputs["Color"],
                    graph.nodes.get("Principled BSDF").inputs["Base Color"],
                )
            if material["surface"] != 22:
                continue
            material["bake_color"] = tuple(material.diffuse_color[:3])
            material.diffuse_color = (0.066, 0.135, 0.043, 1)
            material.use_nodes = True
            n = material.node_tree
            tex = n.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(
                str((R / "canopy.png").resolve()), check_existing=True
            )
            tex.image.pack()
            node = n.nodes.get("Principled BSDF")
            n.links.new(tex.outputs["Color"], node.inputs["Base Color"])
            n.links.new(tex.outputs["Alpha"], node.inputs["Alpha"])
        for im in bpy.data.images:
            if im.packed_file:
                im.filepath = "//" + im.name
    from mathutils import Vector

    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            region = space.region_3d
            region.view_distance = 126
            region.view_location = (-6, -16, 5)
            region.view_rotation = Vector((-29, 98, -31)).to_track_quat("-Z", "Y")
            region.view_perspective = "PERSP"
            space.overlay.show_overlays = False
            space.shading.type = "SOLID"
            space.shading.color_type = "TEXTURE"
            space.shading.show_cavity = True
            space.shading.show_shadows = True
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str((R / "Mansung.blend").resolve()))
    b.pos = [(v.co.x, v.co.z, -v.co.y) for v in mesh.vertices]
b.write("school")
