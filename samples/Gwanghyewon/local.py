from localmap import *
import cv2, random, pickle, gzip
from scipy.ndimage import gaussian_filter

R = Path("gen")
H, roads, waters, land, blocks, s2 = pickle.load(open("scene.pkl", "rb"))
rng = random.Random(2837)


def pack(name, data):
    (R / name).write_bytes(gzip.compress(data, 6, mtime=0))


def h(x, z):
    i = x / 14.0625 + 512
    j = z / 14.0625 + 512
    u, v = int(i), int(j)
    dx = i - u
    dz = j - v
    return float(
        (H[v, u] * (1 - dx) + H[v, u + 1] * dx) * (1 - dz)
        + (H[v + 1, u] * (1 - dx) + H[v + 1, u + 1] * dx) * dz
    )


def src(x, z):
    return ((759.83 + x * 0.09997 - z * 0.00164), (759.84 + z * 0.09997 + x * 0.00164))


def sample(x, z):
    i, j = src(x, z)
    return s2[int(j), int(i)].tolist()


def rot(x, z, t):
    return x * math.cos(t) - z * math.sin(t), x * math.sin(t) + z * math.cos(t)


def local(x, z, angle, ox, oz):
    a, b = rot(x, z, angle)
    return a + ox, b + oz


def school(x, z):
    return local(x, z, -0.089, -6, -3)


def rectangle(x, z, w, d, t=0):
    return [
        local(i * w * 0.5, j * d * 0.5, t, x, z)
        for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ]


def schoolrect(x, z, w, d):
    return [school(*p) for p in rectangle(x, z, w, d)]


# Treat apartment complexes as groups of individual blocks, not solid city blocks.
apart = []
for pts, t in osm("region.xml")[0]:
    if len(pts) > 3 and (
        t.get("building") == "apartments"
        or t.get("landuse") == "residential"
        and "아파트" in t.get("name", "")
    ):
        q = Polygon(pts).buffer(0)
        apart.append(
            (
                q,
                t.get("name", ""),
                int(
                    t.get("building:levels")
                    or (14 if q.area > 12500 or q.centroid.x > 100 else 6)
                ),
            )
        )


def rectinfo(q):
    a, b, c, d, _ = q.minimum_rotated_rectangle.exterior.coords
    center = np.mean([a, b, c, d], axis=0)
    if math.dist(a, b) < math.dist(b, c):
        a, b, c = b, c, d
    return (
        *center,
        math.dist(a, b),
        math.dist(b, c),
        math.atan2(b[1] - a[1], b[0] - a[0]),
    )


def refine():
    for pts, k, n, high, name in blocks:
        q = Polygon(pts)
        if q.distance(Point(-185, 87)) < 25:
            continue
        for poly, app, floors in apart:
            if poly.buffer(3).contains(q.centroid) and q.area > 160:
                k, n, high = "tower", floors, 3 * floors + 1
                break
        if k == "tower" and q.area > 1480:
            x, z, w, d, t = rectinfo(q)
            if d > 24:
                for j in range(max(1, round(d / 38))):
                    xx, zz = local(
                        0, d * ((j + 0.5) / max(1, round(d / 38)) - 0.5), t, x, z
                    )
                    yield rectangle(xx, zz, min(w - 3, 80), 13, t), k, n, high, name
                continue
        if k == "factory" and q.area < 220 and n < 5:
            k = "urban"
            high = n * 3.15
        if k == "factory" and q.area > 18000:
            continue
        yield pts, k, n, high, name


blocks = list(refine())
print("blocks", len(blocks), "apt", len([p for p in blocks if p[1] == "tower"]))
