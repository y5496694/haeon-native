from grades import *
import cv2
from math import cos, sin, pi

# Original 6.25 cm surface map, centred over campus on (-24,57)
S = 4096
img = np.empty((S, S, 3), dtype="uint8")


def pt(a, b):
    return (round((a + 152) * 16), round((b + 71) * 16))


def rect(x, z, w, d, c):
    cv2.rectangle(
        img, pt(x - w * 0.5, z - d * 0.5), pt(x + w * 0.5, z + d * 0.5), c, -1
    )


def path(ps, c, w=0.13, loop=False):
    cv2.polylines(
        img,
        [np.int32([pt(*p) for p in ps])],
        loop,
        c,
        max(1, round(w * 16)),
        cv2.LINE_AA,
    )


def line(x, z, u, v, c, w=0.12):
    path([(x, z), (u, v)], c, w)


def circle(x, z, r, c, w=0.12):
    cv2.circle(img, pt(x, z), round(r * 16), c, max(1, round(w * 16)), cv2.LINE_AA)


def outline(x, z, w, d, c, th=0.12):
    path(
        [
            (x + w * a / 2, z + d * b / 2)
            for a, b in [(-1, -1), (-1, 1), (1, 1), (1, -1)]
        ],
        c,
        th,
        True,
    )


rng = random.Random(42)
W = (231, 225, 203)
img[:] = (81, 103, 51)
rect(-8, -9, 114, 96, (148, 142, 130))
rect(-6, -16, 94, 30, (157, 151, 143))
rect(-76, 36, 30, 98, (173, 155, 130))
rect(-41, 93, 7.5, 149, (128, 126, 122))
rect(-35, 166, 14.6, 44, (134, 131, 125))
rect(-6, 144, 64, 21, (145, 134, 123))
rect(-40.6, 144.5, 8, 76, (135, 132, 125))
rect(-36.5, 172, 9.2, 42, (132, 131, 125))
for xx in [-41.4, -31.9]:
    rect(xx, 167, 1.97, 38, (187, 153, 132))
    rect(xx, 167, 0.39, 38, (220, 182, 69))
for i in range(8):
    rect(-39.5 + i * 0.9, 177, 0.49, 2.9, W)
line(-44, 127, -44, 51, W, 0.12)
line(-43.6, 119, -39, 119, W)
line(-36, 131, -42, 156, W)
# Tree beds and plaza block paving
rect(-2, 22, 82, 11, (144, 132, 117))
for k in range(-40, 41):
    for i in range(14):
        tone = rng.uniform(0.9, 1.08)
        rect(
            k,
            10 + i * 0.69,
            0.985,
            0.665,
            tuple(int(q * tone) for q in [166, 158, 148]),
        )
for i in range(11):
    rect(-35 + 7 * i, 22, 5.1, 2.6, (75, 90, 49))
rect(1, 21, 7, 13, (162, 154, 145))
rect(-12, 29, 54, 3.9, (131, 126, 119))
rect(6, 27, 65, 3, (119, 121, 81))
rect(-2, 28, 14, 5, (140, 134, 122))
rect(-43, 55, 3.9, 113, (152, 151, 139))
for zz in [53, 89]:
    rect(-55, zz, 22, 4.25, (162, 157, 147))
rect(-54, 2, 6, 65, (162, 140, 115))
rect(-67, 14, 15, 42, (172, 139, 109))
rect(-78, 15, 13, 35, (195, 167, 119))
# Faded rubber surface around the smaller, transverse artificial pitch
rect(0, 81, 79, 98, (164, 71, 61))
for k in range(8):
    w = 33 + k * 0.827
    d = 42 + k * 0.84
    r = 6.4 + k * 0.83
    pts = []
    for sx, sz, t in [(1, 1, 0), (-1, 1, 0.5 * pi), (-1, -1, pi), (1, -1, 1.5 * pi)]:
        for j in range(25):
            a = t + j * pi / 48
            pts.append(((w - r) * sx + r * cos(a), 81 + (d - r) * sz + r * sin(a)))
    path(pts, (194, 135, 116), 0.051, True)
rect(0, 81, 65.6, 82.1, (65, 93, 75))
for i in range(14):
    x = (i - 6.5) * 4.47
    rect(x, 81, 4.5, 43.6, [(106, 131, 70), (126, 145, 80)][i % 2])
for s in [-1, 1]:
    # paired practice areas to north and south
    for i in range(15):
        rect(
            (i - 7) * 4.26,
            81 + s * 31.3,
            4.26,
            17.5,
            [(83, 113, 74), (79, 107, 72)][i % 2],
        )
    for x in [-31.25, 31.25]:
        rect(x, 81 + s * 16.7, 0.21, 0.21, W)
        circle(x, 81 + s * 21.6, 0.45, W)
    outline(s * 26.96, 81, 8.6, 21, W)
    outline(s * 29.39, 81, 3.72, 10, W)
    path(
        [
            (s * (24 + 4.8 * cos(a)), 81 + 4.8 * sin(a))
            for a in np.linspace(1.88, 4.4, 46)
        ],
        W,
    )
    circle(s * 24.5, 81, 0.11, W)
    for x in (-28, 28):
        line(x, 81 + s * 43, x, 81 + s * 48.5, (213, 173, 145), 0.071)
outline(0, 81, 62.5, 43.2, W)
line(0, 59.4, 0, 102.6, W)
circle(0, 81, 5.5, W)
circle(0, 81, 0.11, W)
for i in range(3):
    for z in [-1, 1]:
        rect(-24 + i * 2.22, 81 + z * 44, 1.18, 2.85, (211, 172, 135))
for s in [-1, 1]:
    line(-32.2, 81 + 41.05 * s, 32.2, 81 + 41.05 * s, (185, 186, 173), 0.19)
    for j in range(274):
        rect(-32 + j * 0.234, 81 + 41.05 * s, 0.126, 0.085, (56, 60, 53))
# Basketball court, walkways and planting area near the school entrance
rect(4, 144, 45, 21, (54, 141, 133))
outline(4, 144, 28, 15, W)
circle(4, 144, 1.84, W)
line(4, 136.5, 4, 151.5, W)
for s in [-1, 1]:
    outline(4 + 11.1 * s, 144, 5.8, 4.9, W)
    circle(4 + 8.2 * s, 144, 1.81, W)
    path(
        [
            (4 + s * (12.43 - 6.63 * cos(a)), 144 + 6.63 * sin(a))
            for a in np.linspace(-1.57, 1.57, 52)
        ],
        W,
    )
# Baked ambient contact, weathering
mask = np.zeros((S, S), "B")
for x, z, w, d in [
    (0, 0, 83, 15),
    (-8, -32, 90, 14),
    (-85, 57, 26, 39),
    (-12, -47, 40, 10),
    (-14, 7, 10, 5),
    (0, 25, 12, 4),
    (-75, -14, 32, 16),
]:
    cv2.rectangle(mask, pt(x - w / 2, z - d / 2), pt(x + w / 2, z + d / 2), 195, -1)
trees = []


def tree(x, z, h, w=None, brightness=None, typ=None):
    trees.append(
        (
            x,
            float(land(x, z)) - 0.2,
            z,
            h,
            w or h * rng.uniform(0.88, 1.27),
            brightness or rng.uniform(0.81, 1.21),
            rng.randrange(3) if typ is None else typ,
        )
    )
    cv2.circle(mask, pt(x, z), int(4 * h), 135, -1)


for x in [-42, 42]:
    for z in np.arange(25, 132, 4):
        if x < 0:
            continue
        tree(
            x + rng.uniform(-1.4, 2.8),
            z,
            rng.uniform(11.2, 17.5),
            rng.uniform(7.4, 10.6),
        )
        tree(x + 0.72, z + 1, rng.uniform(4, 8))
for j in range(102):
    x = rng.uniform(-100, -47)
    z = rng.uniform(22, 133)
    if (-100 < x < -68 and 27 < z < 82) or (min(abs(z - 53), abs(z - 89)) < 5):
        continue
    tree(x, z, rng.uniform(5, 14))
for x in range(-84, 42, 5):
    tree(x, -55, rng.uniform(7, 14))
for x in range(-24, 42, 5):
    tree(x, 159 + rng.uniform(-2, 4), rng.uniform(4, 9))
for z in range(126, 175, 7):
    tree(-45, z, rng.uniform(6, 10))
for z in [-19, 17]:
    for x in range(-38, 41, 6):
        if abs(x) < 9 or 9 < x < 19 or x > 32:
            continue
        tree(x, z, rng.uniform(3.2, 5.6))
# Screen the edge of the site. No city mesh, map tiles or neighboring schools.
for i in range(740):
    x, z = rng.uniform(-154, 105), rng.uniform(-95, 201)
    if -101 < x < 55 and -67 < z < 180:
        continue
    if -47 < x < -24 and z > 140:
        continue
    tree(x, z, rng.uniform(7, 18))
pack("trees.gz", np.array(trees, "<f4").tobytes())


def blur(s):
    return cv2.resize(
        cv2.GaussianBlur(cv2.resize(mask, (1024, 1024)), (0, 0), s), (S, S)
    ).astype("f")


noise = np.random.default_rng(379)
surface = 1 - blur(4) * 0.0026 - blur(14) * 0.00125
for n, strength in [
    (40, 0.036),
    (137, 0.042),
    (650, 0.029),
    (2048, 0.029),
    (4096, 0.028),
]:
    surface += cv2.resize(
        noise.normal(0, strength, (n, n)).astype("f"),
        (S, S),
        interpolation=cv2.INTER_CUBIC,
    )
for i in range(3):
    img[:, :, i] = np.clip(img[:, :, i] * surface, 0, 255)
# Local soil, dry leaves and contact around trunks.
roots = [(x, z, h) for x, y, z, h, w, k, t in trees]
roots.extend((x, 24.92, 6.5) for x in [-38, -32, -25, -20, 4, 11, 20, 29, 36])
roots.extend((x, 14.8, 5.2) for x in [-32, -23, 19, 26, 35])
for a, b, h in roots:
    x, z = pt(a, b)
    if not (24 < x < S - 24 and 24 < z < S - 24):
        continue
    v, u = np.mgrid[-24:24, -24:24]
    r = np.hypot(u, v) * 8 / max(h, 6)
    bark = np.clip(1.1 - r / 11 + noise.normal(0, 0.19, r.shape), 0, 1.0)[:, :, None]
    soil = img[z - 24 : z + 24, x - 24 : x + 24]
    soil[:] = np.clip(
        (soil * (1 - bark) + [64, 49, 31] * bark)
        * np.clip(0.38 + r * 0.069, 0.38, 1)[:, :, None],
        0,
        255,
    )
cv2.imwrite("gen/campus.jpg", img[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 94])
# Pack four Cycles-rendered views in a texture atlas.
cards = [
    cv2.resize(
        cv2.imread("resources/bake-tree%d.png" % i, -1),
        (768, 768),
        interpolation=cv2.INTER_AREA,
    )
    for i in range(4)
]
atlas = np.vstack([np.hstack(cards[:2]), np.hstack(cards[2:])])
cv2.imwrite("gen/canopy.png", atlas)
print("trees", len(trees))
