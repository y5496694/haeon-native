from local import *
from model import Geo, shade
import mapbox_earcut as ear
from shapely.geometry.polygon import orient

b = Geo()
rng = random.Random(45)
rand = rng.uniform
pick = rng.choice
cc = [
    (200, 195, 179),
    (169, 157, 140),
    (191, 174, 146),
    (178, 158, 148),
    (212, 208, 198),
    (192, 184, 169),
    (184, 155, 127),
]
roof = [
    (94, 118, 104),
    (74, 113, 108),
    (152, 142, 126),
    (159, 152, 140),
    (76, 82, 88),
    (122, 63, 51),
    (65, 104, 130),
    (51, 98, 135),
    (129, 132, 121),
]
# Fill missing residential lots only on developed land, staying clear of streets.
mask = np.zeros((2400, 2400), "B")


def pt(p):
    return np.int32(np.array(p) + 1200)


for p, w, *_ in roads:
    cv2.polylines(mask, [pt(p)], False, 1, round(w + 5))
for p, w in waters:
    cv2.polylines(mask, [pt(p)], False, 1, round(w * 2 + 9))
for p, k in land:
    if k in (
        "wood",
        "park",
        "farmland",
        "pitch",
        "bus_station",
        "school",
        "parking",
        "water",
        "sports_centre",
    ):
        cv2.fillPoly(mask, [pt(p)], 1)
for p, *rest in blocks:
    cv2.fillPoly(mask, [pt(p)], 1)
    cv2.polylines(mask, [pt(p)], True, 1, 6)
cv2.fillPoly(
    mask,
    [
        pt(
            [
                (-295, 171),
                (-280, 9),
                (-120, -60),
                (18, -94),
                (88, 11),
                (60, 155),
                (-40, 190),
            ]
        )
    ],
    1,
)
extras = []
for pts, w, cls, *_ in roads:
    if w < 4 or w > 10:
        continue
    l = LineString(pts)
    for d in np.arange(6, min(2500, l.length), 14):
        p = l.interpolate(d)
        q = l.interpolate(d + 2)
        t = math.atan2(q.y - p.y, q.x - p.x)
        if abs(p.x) > 1100 or abs(p.y) > 1100:
            continue
        for s in [-1, 1]:
            wd = rand(7, 12)
            dep = rand(7.5, 16)
            x, z = local(0, s * (dep * 0.5 + w * 0.5 + 3.8), t, p.x, p.y)
            red, g, bl = sample(x, z)
            if max(red, bl) < 78 or (g - red > 20 and red < 120):
                continue
            st = rectangle(x, z, wd, dep, t)
            x0, z0, x1, z1 = np.int32(Polygon(st).bounds) + 1200
            if mask[z0 : z1 + 1, x0 : x1 + 1].any():
                continue
            n = pick([1, 1, 2, 2, 3, 4] if math.hypot(x, z) < 650 else [1, 1, 1, 2])
            extras.append((st, "house" if n == 1 else "urban", n, 3.1 * n + 1, ""))
            cv2.fillPoly(mask, [pt(st)], 1)
print("inferred", len(extras))
for pts, k, n, high, name in blocks + extras:
    q = orient(Polygon(pts).buffer(0), sign=1.0)
    if not q.is_valid or q.is_empty:
        continue
    x, z, w, d, t = rectinfo(q)
    dist = math.hypot(x, z)
    center = h(x, z)
    top = center + high
    a = np.array(q.exterior.coords[:-1], dtype="d")
    bottom = min([h(*p) for p in a] + [center]) - 1.5
    base = pick(cc)
    if k == "tower":
        base = pick([(212, 209, 198), (185, 189, 186), (205, 196, 183)])
    isShed = k in ("house", "factory")
    if isShed:
        base = shade(base, rand(0.78, 1))
    if k == "school":
        base = (181, 145, 118)
    color = shade(pick(roof), rand(0.92, 1.04)) if k != "tower" else (146, 146, 134)
    for j, (px, pz) in enumerate(a):
        nx, nz = a[(j + 1) % len(a)]
        l = math.hypot(nx - px, nz - pz)
        if l < 0.05:
            continue
        # Exterior normals in x/right,y/up,z/south frame
        uu = max(1, round(l / (4 if k == "tower" else 3.55)))
        vv = max(1, n if k != "factory" else 1)
        dh = (center - bottom) * vv / high
        uv = [(0, -dh), (0, vv), (uu, vv), (uu, -dh)]
        mat = (11 if k == "tower" else (10 if k == "factory" else 6)) if l > 2.5 else 2
        b.face(
            [(px, bottom, pz), (px, top, pz), (nx, top, nz), (nx, bottom, nz)],
            base,
            mat,
            uv,
        )
        if dist < 625 and l > 4:
            b.box(
                (px + nx) / 2,
                top + 0.13,
                (pz + nz) / 2,
                l + 0.1,
                0.42,
                0.23,
                shade(base, 0.92),
                2,
                math.atan2(nz - pz, nx - px),
            )
    for i, j, k2 in ear.triangulate_float64(a, np.uint32([len(a)])).reshape(-1, 3):
        b.face([(a[s, 0], top, a[s, 1]) for s in [k2, j, i]], color, 5 if isShed else 2)
    if q.area > w * d * 0.68:
        b.hit.append([x, z, w * 0.5, d * 0.5, math.cos(t), math.sin(t), top])
    else:
        for i, j in zip(a, np.roll(a, -1, axis=0)):
            length = math.dist(i, j)
            u = np.mean([i, j], axis=0)
            v = (j - i) / max(0.01, length)
            b.hit.append([*u, length / 2, 0.97, v[0], v[1], top])
    if dist < 1100 and w > 7 and d > 6 and not isShed:
        for i in range(min(4, 1 + int(w / 22))):
            xx, zz = local(rand(-0.33, 0.33) * w, rand(-0.25, 0.25) * d, t, x, z)
            if not q.contains(Point(xx, zz)):
                continue
            b.box(xx, top + 0.76, zz, 2.86, 1.57, 2.83, shade(base, 0.88), 2, t)
            b.box(xx, top + 1.62, zz, 3.21, 0.18, 3.07, shade(color, 1.09), 5, t)
    if k == "tower":
        for i in range(max(1, int(w / 12))):
            xx, zz = local(
                (i + 0.5) * w / max(1, int(w / 12)) - 0.5 * w, -0.49 * d, t, x, z
            )
            b.box(
                xx,
                (top + bottom) / 2 + 1,
                zz,
                3.3,
                top - bottom + 2,
                2.97,
                shade(base, 0.88),
                2,
                t,
            )
    if isShed and w > 6 and d > 4 and q.area > w * d * 0.86:
        for s in [-1, 1]:
            uv = [(-0.52, 0), (-0.52, 0.53 * s), (0.52, 0.53 * s), (0.52, 0)]
            p = [
                (*local(i * w, j * d, t, x, z), top + (0.08 if j else min(2, d * 0.16)))
                for i, j in uv
            ]
            if s < 0:
                p.reverse()
            b.face([(i, y, j) for i, j, y in p], color, 5)


# Vehicles with cabin, glasshouse, tyres and front/rear lights.
def car(x, z, t, bus=False):
    y = h(x, z)

    def box1(i, u, j, w, H, d, c, m=0):
        a, c0 = local(i, j, t, x, z)
        b.box(a, y + u, c0, w, H, d, c, m, t)

    color = pick(
        [
            (203, 204, 198),
            (244, 239, 226),
            (164, 163, 158),
            (67, 72, 77),
            (174, 46, 29),
            (44, 58, 68),
            (52, 74, 99),
        ]
    )
    if bus:
        box1(0, 1.4, 0, 2.5, 2.75, 9.7, (206, 196, 166))
        box1(0, 1.83, 0, 2.56, 1.12, 9.76, (39, 54, 62), 3)
        box1(0, 0.82, 0, 2.55, 0.5, 9.76, (48, 110, 113))
        return
    box1(0, 0.59, 0, 1.79, 0.8, 4.33, color)
    box1(0, 1.1, 0.1, 1.66, 0.62, 2.77, (39, 54, 62), 3)
    box1(0, 1.46, 0.15, 1.52, 0.14, 2, color)
    for s in [-1, 1]:
        box1(0.59 * s, 0.69, 2.16, 0.45, 0.19, 0.08, (169, 26, 13))
        for zz in [-1.29, 1.29]:
            box1(0.852 * s, 0.31, zz, 0.18, 0.57, 0.62, (30, 31, 32))


for a, p in [
    ((24, -71), (64, 4)),
    ((-30, -110), (37, -124)),
    ((83, 19), (102, 88)),
    ((-107, -36), (-63, -44)),
]:
    t = math.atan2(p[1] - a[1], p[0] - a[0])
    for j in range(int(math.dist(a, p) / 2.75) - 1):
        if rand(0, 1) < 0.72:
            car(*local(j * 2.75 + 1.36, -3.8, t, *a), t)
for n in range(6):
    car(158 + 4 * n, -78 - n, -0.32, True)
for p, w, _, n, bridge in roads:
    if w < 5.5:
        continue
    l = LineString(p)
    for d0 in np.arange(rand(15, 60), min(4000, l.length), rand(48, 96)):
        p0 = l.interpolate(d0)
        p1 = l.interpolate(d0 + 1)
        if math.hypot(p0.x, p0.y) > 710:
            continue
        t = math.atan2(p1.y - p0.y, p1.x - p0.x)
        s = pick([-1, 1])
        car(*local(0, s * w * 0.225, t, p0.x, p0.y), t + s * math.pi / 2)
# Lamps and power lines along local roads
for p, w, kind, name, br in roads:
    if w < 5 or br:
        continue
    route = LineString(p)
    poles = []
    for di in np.arange(7, route.length - 1, 37):
        v = route.interpolate(di)
        to = route.interpolate(di + 1)
        if math.hypot(v.x, v.y) > 485:
            continue
        t = math.atan2(to.y - v.y, to.x - v.x)
        x, z = local(0, w * 0.5 + 0.82, t, v.x, v.y)
        y = h(x, z)
        b.box(x, y + 4.7, z, 0.18, 9.65, 0.18, (128, 127, 115), 2, t)
        b.box(x, y + 8.64, z, 0.105, 0.13, 1.95, (95, 98, 97), 0, t)
        poles.append((x, y + 8.81, z))
        if len(poles) > 1:
            a0, b0 = poles[-2:]
            if math.dist(a0, b0) > 42:
                continue
            for n0 in [-0.56, 0.56]:
                old = None
                for j in range(7):
                    u = j / 6
                    q = (
                        np.array(a0) * (1 - u)
                        + np.array(b0) * u
                        + np.array([n0, -math.sin(math.pi * u) * 0.74, n0])
                    )
                    if j:
                        b.face(
                            [old, q, q + [0, 0.033, 0], old + [0, 0.033, 0]],
                            (57, 56, 54),
                        )
                    old = q
for i in range(4):
    for j in range(8):
        if j in [4, 5, 6]:
            continue
        x, z = school(-36 + 9 * j, 14 + i * 0.48)
        b.box(x, 0.44, z, 6, 0.85, 0.66, (62, 90, 37), 2, -0.089)
b.write("village")
# Vegetation points. Reject roads, courtyards and existing structures.
trees = []


def tree(x, z, ht=0):
    ht = ht or rand(5.4, 14.6)
    trees.append(
        [
            x,
            h(x, z) - 0.38,
            z,
            ht,
            ht * rand(0.75, 1.26),
            rand(0.73, 1.17),
            rng.randrange(4),
        ]
    )


for j in range(76000):
    x, z = rand(-1800, 1800), rand(-1780, 1780)
    r, g, bl = sample(x, z)
    if abs(x) < 1180 and abs(z) < 1180 and mask[round(z) + 1200, round(x) + 1200]:
        continue
    if g - r > 8 and r < 73 and g > bl + 8 and g < 110:
        tree(x, z)
for p, w, _, n, _ in roads:
    if w < 4.1:
        continue
    l = LineString(p)
    for s in [-1, 1]:
        for u in np.arange(5, l.length, rand(9, 21)):
            a = l.interpolate(u)
            c = l.interpolate(u + 1)
            if math.hypot(a.x, a.y) > 1020:
                continue
            x, z = local(
                0, s * (0.5 * w + 2.3), math.atan2(c.y - a.y, c.x - a.x), a.x, a.y
            )
            if not mask[int(z) + 1200, int(x) + 1200] and rand(0, 1) < 0.68:
                tree(x, z, rand(4.1, 8.3))
for x in [-40, 40]:
    for z in np.arange(30, 131, 6):
        if x < 0:
            continue
        tree(*school(x + rand(-0.65, 0.65), z + rand(-0.7, 0.7)), rand(7.4, 12.5))
for z in [-19, -55]:
    for x in np.arange(-42 if z != -57 else -80, 40 if z != -57 else 18, 6.66):
        if -10 < x < 18:
            continue
        if x < 33:
            tree(*school(x, z), rand(4, 7.9))
for i in range(18):
    tree(*school(44, 34 + 5.12 * i), rand(7, 13))
for i in range(17):
    tree(*school(-37 + i * 4.97, 159), rand(7.5, 11))
for j in range(97):
    x, z = rand(-115, -58), rand(0, 106)
    if -111 < x < -66 and 31 < z < 85:
        continue
    tree(x, z)
for j in range(47):
    tree(rand(-255, -130), rand(150, 178))
for i in range(125):
    t = rand(0, math.tau)
    r = rand(65, 175)
    x, z = math.cos(t) * r, math.sin(t) * r
    if not mask[int(z) + 1200, int(x) + 1200]:
        tree(x, z)
for k in range(3800):
    x, z = rand(-680, 680), rand(-680, 680)
    if mask[1200 + int(z), 1200 + int(x)] or math.hypot(x, z) < 115:
        continue
    if max(sample(x, z)) > 130 and rand(0, 1) < 0.6:
        continue
    tree(x, z, rand(2.9, 9.4))
print("trees", len(trees))
pack("trees.gz", np.array(trees, "<f4").tobytes())
