from localmap import *
import cv2, gzip, random, pickle
from scipy.ndimage import gaussian_filter
from shapely.ops import unary_union

rng = random.Random(113)
R = Path("gen")
R.mkdir(exist_ok=True)


def pack(name, data):
    (R / name).write_bytes(gzip.compress(data, 5, mtime=0))


# Terrain in local metres, north is -Z. Interpolate Terrarium heights in the Web Mercator grid.
S = 1025
line = np.linspace(-7200, 7200, S)
a, b = np.meshgrid(line, line)


def geth():
    atlas = np.zeros((4 * 256, 3 * 256), "f")
    tiles = list(Path(".").glob("h_12_*.png"))
    x0 = min(int(p.stem.split("_")[2]) for p in tiles)
    y0 = min(int(p.stem.split("_")[3]) for p in tiles)
    atlas = np.zeros(
        (
            (max(int(p.stem.split("_")[3]) for p in tiles) - y0 + 1) * 256,
            (max(int(p.stem.split("_")[2]) for p in tiles) - x0 + 1) * 256,
        ),
        "f",
    )
    for p in tiles:
        _, _, x, y = p.stem.split("_")
        i, j = (int(x) - x0) * 256, (int(y) - y0) * 256
        bl, g, red = cv2.split(cv2.imread(str(p)).astype("f"))
        atlas[j : j + 256, i : i + 256] = red * 256 + g + bl / 256 - 32768
    x = ((lon + a / 89022 + 180) / 360 * 4096 - x0) * 256 - 0.5
    y = (
        (1 - np.arcsinh(np.tan(np.radians(lat - b / 110977))) / math.pi) * 2048 - y0
    ) * 256 - 0.5
    q = cv2.remap(
        atlas,
        x.astype("f"),
        y.astype("f"),
        cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
    q = gaussian_filter(q, 1.65)
    print("Elevation", q.min(), q[512, 512], q.max(), flush=True)
    q -= q[512, 512]
    # Keep the playing field level, fade into the terrain beyond the campus perimeter.
    m = np.clip(np.maximum(abs(a + 30) - 146, abs(b - 37) - 119) / 110, 0, 1)
    return (q * m * m * (3 - 2 * m)).astype("f")


def spectral():
    cf, cg = [
        np.load(next(Path(".").glob("S2C_52SC" + k + "*.npy"))).transpose(1, 2, 0)
        for k in "FG"
    ]
    # Two overlapping July 10 Sentinel-2 granules, UTM zone 52N.
    cf[:520] = cg[:520]
    return np.ascontiguousarray(cf)


H = geth()
pack("relief.gz", np.rint(H * 30).astype("<i2").tobytes())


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


s2 = spectral()


# input UTM grid convergence ~-0.94 degrees; metric coordinates recentered on the school
def src(x, z):
    return ((759.83 + x * 0.09997 - z * 0.00164), (759.84 + z * 0.09997 + x * 0.00164))


def sample(x, z):
    i, j = src(x, z)
    return s2[int(j), int(i)].tolist()


R.joinpath("bands.rgb").write_bytes(s2.tobytes())
pack("bands.gz", s2.tobytes())
xml = next(p for p in ("wider.xml", "region.xml", "osm.xml") if Path(p).is_file())
ways, nodes = osm(xml)
print("OSM", xml, len(ways), len(nodes), flush=True)


def school(x, z):
    return (
        x * math.cos(0.089) + z * math.sin(0.089) - 6,
        z * math.cos(0.089) - x * math.sin(0.089) - 3,
    )


def square(x, z, w, d, theta=0):
    u, v = math.cos(theta), math.sin(theta)
    return [
        (x + i * w * 0.5 * u - j * d * 0.5 * v, z + i * w * 0.5 * v + j * d * 0.5 * u)
        for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ]


def schoolrect(x, z, w, d):
    return [school(*p) for p in square(x, z, w, d)]


roads = []
waters = []
fields = []
land = []
zones = []
widths = {
    "trunk": 9.5,
    "primary": 12.5,
    "secondary": 10,
    "tertiary": 8,
    "trunk_link": 6,
    "residential": 5.1,
    "unclassified": 5.8,
    "service": 4,
    "footway": 1.8,
    "path": 1.8,
    "cycleway": 2.4,
    "track": 3.2,
    "pedestrian": 3.1,
    "living_street": 5,
}
for pts, t in ways:
    l = LineString(pts)
    if l.distance(Point(0, 0)) > 2800:
        continue
    if t.get("waterway") in ("river", "stream", "canal", "ditch", "drain"):
        waters.append(
            (
                pts,
                20
                if t.get("name") == "칠장천"
                else 7
                if t["waterway"] == "stream"
                else 3,
            )
        )
    if "highway" in t:
        cls = t.get("highway")
        w = widths.get(cls, 4)
        if l.distance(Point(-48, 40)) < 7 and l.length < 255:
            continue
        roads.append((pts, w, cls, t.get("name", ""), "bridge" in t))
    if len(pts) > 3 and l.is_closed:
        k = t.get("landuse") or t.get("amenity") or t.get("leisure") or t.get("natural")
        if k and k not in ("building", "yes"):
            land.append((pts, k))
        if k in ("industrial", "apartments", "residential", "school"):
            zones.append((Polygon(pts).buffer(0), k))
roads.extend(
    [
        (
            [(-99, -44), (-66, -58), (18, -76), (64, 2), (65, 53), (78, 121)],
            5.4,
            "service",
            "",
            False,
        ),
        ([(50, 19), (44, -7), (40, -44), (22, -74)], 5.3, "service", "", False),
    ]
)
roads.sort(key=lambda p: p[1])
bs = buildings()
blocks = []
campus = Polygon(
    [(-117, -39), (12, -65), (59, -4), (50, 135), (-39, 137), (-52, 104), (-117, 108)]
)
roadGeo = unary_union(
    [LineString(p).buffer(w * 0.46) for p, w, _, _, _ in roads if w >= 4]
).buffer(0)


def typ(q):
    for b, k in zones:
        if b.contains(q):
            return k
    return "town"


for q, t in bs:
    if q.is_empty or q.area < 20:
        continue
    x, z = q.centroid.coords[0]
    if abs(x) > 2110 or abs(z) > 1980 or campus.intersects(q) or q.area > 33000:
        continue
    if q.area < 80 and max(abs(x), abs(z)) > 1500:
        continue
    if roadGeo.intersection(q).area > q.area * 0.34:
        continue
    if q.geom_type == "MultiPolygon":
        q = max(q.geoms, key=lambda a: a.area)
    k = typ(Point(x, z))
    area = q.area
    name = t.get("@name", "")
    color = sample(x, z)
    if "아파트" in name or (k == "apartments" and area > 215):
        k = "tower"
    elif area > 950 or k == "industrial":
        k = "factory"
    elif k == "school":
        k = "school"
    elif z > 120 and x > -700 and x < 368 and z < 780 and max(color) > 85:
        k = "urban"
    elif area < 205:
        k = "house"
    else:
        k = "town"
    floors = t.get("num_floors") or (
        rng.choice([12, 15, 16])
        if k == "tower"
        else rng.choice([2, 3, 3, 4, 5])
        if k == "urban"
        else rng.choice([1, 1, 2])
        if k == "house"
        else rng.choice([2, 3, 4])
        if k == "town"
        else 3
    )
    high = t.get("height") or (
        rng.uniform(6.2, 11) if k == "factory" else floors * 3.22 + 0.65
    )
    pts = list(q.simplify(0.52, preserve_topology=True).exterior.coords[:-1])
    blocks.append((pts, k, floors, high, name))
print(
    "buildings",
    len(blocks),
    "roads",
    len(roads),
    "water",
    len(waters),
    "types",
    __import__("collections").Counter(k for pts, k, *o in blocks),
    flush=True,
)
if __name__ == "__main__":
    pickle.dump((H, roads, waters, land, blocks, s2), open("scene.pkl", "wb"))
