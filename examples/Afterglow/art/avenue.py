"""Street kit, decals and lighting. Metres, Y up, left/right traffic lanes at ±2 and ±6m."""

from pathlib import Path
import numpy as np, struct, json, random, sys, math, shutil
from PIL import Image, ImageDraw, ImageFont

A = Path(__file__).resolve().parent
out = A.parent / "assets"
sys.path.insert(0, str(A.parents[2] / "cli"))
from motion_glb import encode

random.seed(7654)
# Bilingual retail lightbox atlas, one 1024 x 256 strip per tenant.
brands = [
    "여울 사진관",
    "서림약국",
    "KIOSK  24",
    "동백 식당",
    "월광상회",
    "MOTEL   M",
    "동양전기",
    "새벽 세탁",
    "해진 수산",
    "금성 노래방",
    "NEON FM",
    "현대 인쇄",
    "항구 포차",
    "은하 극장",
    "STEREO",
    "도원 만두",
    "남부 전파사",
    "한강 공업사",
    "청람 서점",
    "PARKING",
    "옥상 다방",
    "제일 금속",
    "만선 횟집",
    "SABLE  LAB",
    "명동 국수",
    "세광 부동산",
    "한빛 신용",
    "바다 유통",
    "LIMINAL",
    "솔빛 안경",
    "야간 정비",
    "카페 파도",
]
codes = [
    "FILM  /  PRINT",
    "MEDICAL +",
    "CONVENIENCE",
    "짬뽕  ·  탕수육",
    "OPEN  24H",
    "ROOMS  5F",
    "ELECTRICAL",
    "CLEANING",
    "FISH MARKET",
    "KARAOKE  B1",
    "91.4 MHz",
    "PRESS",
    "OPEN  18 — 04",
    "CINEMA",
    "HI-FI  /  AUDIO",
    "SINCE  1987",
    "AUDIO  ·  TV",
    "AUTOMOTIVE",
    "BOOKS",
    "주차장   →",
    "COFFEE",
    "METALWORK",
    "매운탕  ·  활어",
    "STUDIO  3F",
    "손칼국수",
    "02  985  1024",
    "BANK",
    "WHOLESALE",
    "DESIGN",
    "EYEWEAR",
    "AUTO SERVICE",
    "COFFEE  /  BAR",
]
pal = [
    ("152035", "ffe9b2"),
    ("daf4f6", "007760"),
    ("1a5cac", "fff8cd"),
    ("c8230a", "ffeebe"),
    ("181315", "ff5435"),
    ("210c25", "fe8ac7"),
    ("e9daca", "221e19"),
    ("0e323e", "45e9ed"),
]
im = Image.new("RGB", (4096, 2048))
d = ImageDraw.Draw(im)
for i, b in enumerate(brands):
    x = i % 4 * 1024
    y = i // 4 * 256
    bg, fg = ["#" + c for c in pal[(i + i // 8 * 3) % 8]]
    d.rectangle((x, y, x + 1023, y + 255), bg)
    if i % 3 != 2:
        d.rectangle((x + 14, y + 14, x + 1009, y + 241), outline=fg, width=5)

    def put(x, y, txt, n, c):
        font = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", n)
        d.text((x, y), txt, c, font, anchor="mm", stroke_width=1, stroke_fill=c)

    put(x + 510, y + 96, b, min(130, int(840 / len(b))) if not b.isascii() else 122, fg)
    put(x + 512, y + 199, codes[i], 41, fg)
im.save(out / "shops.png")
for texture in ["tar", "bump", "arm", "evening"]:
    assert (out / (texture + ".jpg")).is_file()
materials = {}


def surface(name, col, metal=0, r=0.61, glow=0, **kw):
    materials["bind_" + name] = dict(
        color="#" + col, metal=metal, roughness=r, glow=glow, **kw
    )


surface("Jet", "18202b", 0.42, 0.31)
surface("Silver", "748194", 0.78, 0.27)
surface("Concrete", "82818b")
surface("Grit", "484856")
surface("Tile", "767789", 0.05, 0.44)
surface("Room", "405268", 0.48, 0.17)
surface("Shop", "c4cace", 0.14, 0.32)
surface("Sign", "ffffff", 0, 0.3, 1.7, texture="shops")
surface("Sodium", "ffb459", 0.1, 0.19, 5.4)
surface("Strip", "a6eeff", 0, 0.2, 5)
surface("Ruby", "ff2311", 0.12, 0.18, 6)
surface("Signal", "21ffc6", 0.12, 0.18, 4)
surface("Amber", "ff9c11", 0.1, 0.38)
surface("Beam", "ccedff", 0, 0.2, 6)
surface("Road", "9ca3b3", 0.15, 0.39, texture="tar", normal="bump", orm="arm")
surface("LampRed", "ff1638", 0, 0.4, 12)
surface("LampBlue", "1873ff", 0, 0.4, 13)
surface("Pad", "ffb943", 0, 0.21, 3)
parts = {}


def quad(m, p, n, uv=(0, 0, 1, 1)):
    v, ns, t, f = parts.setdefault(m, ([], [], [], []))
    k = len(v)
    v.extend(p)
    ns.extend([n] * 4)
    a, b, c, e = uv
    t.extend([(a, e), (c, e), (c, b), (a, b)])
    f.extend([k, k + 1, k + 2, k, k + 2, k + 3])


def box(m, x, y, z, w, h, l):
    a = x - w * 0.5
    b = x + w * 0.5
    c = y - h * 0.5
    e = y + h * 0.5
    g = z - l * 0.5
    j = z + l * 0.5
    for v, n in [(j, 1), (g, -1)]:
        quad(m, [(a, c, v), (b, c, v), (b, e, v), (a, e, v)], (0, 0, n))
    for v, n in [(a, -1), (b, 1)]:
        quad(m, [(v, c, g), (v, c, j), (v, e, j), (v, e, g)], (n, 0, 0))
    for v, n in [(c, -1), (e, 1)]:
        quad(m, [(a, v, g), (b, v, g), (b, v, j), (a, v, j)], (0, n, 0))


def sign(i, x, y, z, w, h):
    u = i % 4 / 4
    v = i // 4 / 8
    quad(
        "Sign",
        [
            (x - w / 2, y - h / 2, z),
            (x + w / 2, y - h / 2, z),
            (x + w / 2, y + h / 2, z),
            (x - w / 2, y + h / 2, z),
        ],
        (0, 0, 1),
        (u + 0.001, v + 0.001, u + 0.249, v + 0.124),
    )


def write(name):
    gl = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"primitives": []}],
        "buffers": [{}],
        "bufferViews": [],
        "accessors": [],
        "materials": [],
    }
    raw = bytearray()

    def stream(data, k):
        a = np.array(data, dtype=("<u4" if not k else "<f4"))
        ix = len(gl["accessors"])
        gl["bufferViews"].append(
            dict(buffer=0, byteOffset=len(raw), byteLength=a.nbytes)
        )
        raw.extend(a.tobytes())
        gl["accessors"].append(
            dict(
                bufferView=ix,
                count=len(a),
                componentType=5126 if k else 5125,
                type="VEC" + str(k) if k else "SCALAR",
                **(dict(min=a.min(0).tolist(), max=a.max(0).tolist()) if k else {})
            )
        )
        return ix

    for m, (v, n, t, i) in parts.items():
        gl["meshes"][0]["primitives"].append(
            dict(
                material=len(gl["materials"]),
                indices=stream(i, 0),
                attributes=dict(
                    POSITION=stream(v, 3), NORMAL=stream(n, 3), TEXCOORD_0=stream(t, 2)
                ),
            )
        )
        gl["materials"].append(
            {
                "name": m,
                "pbrMetallicRoughness": {
                    "baseColorFactor": [
                        (v / 255) ** 2.2
                        for v in bytes.fromhex(materials["bind_" + m]["color"][1:])
                    ]
                    + [1]
                },
            }
        )
    (out / (name + ".glb")).write_bytes(encode(gl, raw))
    parts.clear()


quad(
    "Road", [(-340, 0, -340), (340, 0, -340), (340, 0, 340), (-340, 0, 340)], (0, 1, 0)
)
write("road")
# Reusable street frontages. Back + side walls continuous around the block.
for k in range(16):
    floors = [4, 7, 12, 5, 6, 3, 7, 17, 4, 8, 10, 5, 3, 6, 20, 4][k]
    h = 4 + floors * 3.4
    stone = ["Concrete", "Grit", "Jet", "Silver"][k % 4]
    box("Room", 0, h / 2 + 2, -7.53, 14.96, h - 4, 14.96)
    box("Grit", 0, 2, -8.034, 14.98, 4, 14)
    for i in range(floors + 1):
        y = i * 3.4 + 4
        box(stone, 0, y, -0.066, 15, 0.41 if k % 3 else 0.79, 0.37)
        if k % 4 == 1:
            box("Silver", 0, y + 0.29, 0.153, 14.99, 0.042, 0.084)
    for x in [-7.38, 7.38] + ([-3.7, 0, 3.7] if k % 3 else [-6, -1.8, 1.8, 6]):
        box(stone, x, h / 2 + 1.95, 0.011, 0.23 if k % 3 else 0.52, h - 3.77, 0.32)
    box("Concrete", 0, h + 0.1, -7.45, 15, 0.34, 15.2)
    box("Grit", 1, h + 1.36, -7, 6, 2.5, 7)
    box("Silver", -3, h + 3.5, -5, 0.11, 7, 0.11)
    box("Ruby", -3, h + 7, -5, 0.17, 0.24, 0.17)
    if k in [2, 6, 7, 10, 14]:
        for s in [-1, 1]:
            box(
                "Strip" if k % 2 else "Sodium",
                s * 7.36,
                h * 0.5 + 3,
                0.203,
                0.057,
                h - 6,
                0.072,
            )
        box("Strip", 0, h - 0.14, 0.183, 14.85, 0.106, 0.095)
    for b in range(2):
        x = -3.75 + b * 7.5
        ix = (k * 7 + b * 13) % 32
        box("Shop", x, 1.56, 0.218, 7.2, 2.82, 0.13)
        for i in range(6):
            box("Jet", x - 3.5 + 1.4 * i, 1.53, 0.334, 0.084, 3.06, 0.16)
        for y in [0.29, 0.91, 2.43, 2.86]:
            box("Silver", x, y, 0.367, 7.12, 0.055, 0.157)
        box("Jet", x, 3.456, -0.125, 7.46, 1.19, 0.62)
        sign(ix, x, 3.457, 0.197, 7.28, 1.11)
        box("Jet", x, 2.835, 0.11, 7.37, 0.119, 1.21)
        box("Sodium" if ix % 3 else "Strip", x, 2.786, 0.644, 6.96, 0.054, 0.073)
        box("Concrete", x, 0.149, -0.004, 7.31, 0.113, 1.2)
        for dx in [-3.66, 3.66]:
            box(stone, x + dx, 1.48, 0.139, 0.158, 2.93, 0.55)
        if (k + b) % 3:
            box("Jet", x - 2.63, 0.76, 0.699, 0.76, 1.29, 0.108)
            sign((ix + 9) % 32, x - 2.63, 1.127, 0.759, 0.701, 0.35)
            for i in range(5):
                box(
                    "Sodium",
                    x - 2.63,
                    0.834 - 0.121 * i,
                    0.763,
                    0.51 - i * 0.05,
                    0.021,
                    0.035,
                )
        if (k + b) % 4 == 0:
            box("Concrete", x - 2.57, 1.109, 0.519, 1.27, 1.96, 0.86)
            box("Strip", x - 2.57, 1.56, 0.965, 1.13, 0.759, 0.06)
            for u in range(7):
                for t in range(2):
                    box(
                        ["Ruby", "Silver", "Amber", "Jet"][u % 4],
                        x - 3.02 + u * 0.15,
                        1.4 + t * 0.32,
                        1,
                        0.105,
                        0.23,
                        0.042,
                    )
            box("Jet", x - 2.57, 0.48, 0.963, 0.83, 0.211, 0.049)
    if k % 3 != 1:
        x = 5.82 if k % 2 else -5.68
        box("Jet", x, 7.23, 1.05, 1.46, 5.184, 0.39)
        for i in range(5):
            sign((i + 2 * k) % 32, x, 5.25 + i * 0.98, 1.26, 1.35, 0.91)
        for y in [5.19, 9.36]:
            box("Silver", x, y, 0.574, 0.095, 0.094, 1.08)
    if k % 4 != 2:
        for y in [4.82, 8.21]:
            for x in [-4.65, -2.7]:
                box("Concrete", x, y, 0.43, 1.43, 0.82, 0.62)
                for n in range(7):
                    box("Jet", x, y - 0.27 + n * 0.082, 0.75, 1.197, 0.035, 0.03)
    write("house" + str(k))
# Street lighting, traffic signals, bollards, cast-iron rails and utility wires
box("Silver", 0, 3.781, 0, 0.122, 7.561, 0.122)
box("Jet", 0, 0.587, 0, 0.244, 1.174, 0.244)
box("Silver", 0, 7.509, 1.328, 0.117, 0.11, 2.717)
box("Jet", 0, 7.461, 2.757, 0.486, 0.16, 1.355)
box("Sodium", 0, 7.372, 2.757, 0.373, 0.047, 1.227)
for y in [0.34, 0.76]:
    box("Amber", 0, y, 0, 0.25, 0.124, 0.25)
box("Jet", 0, 4.758, 0.388, 0.112, 1.94, 0.707)
for i in range(7):
    box("Silver", 0, 4.12 + 0.194 * i, 0.76, 0.077, 0.078, 0.113)
for i in range(12):
    x = i * 2.5
    z = 0
    y = 7.543 - 1.03 * math.sin(math.pi * i / 12)
    t = 7.543 - 1.03 * math.sin(math.pi * (i + 1) / 12)
    for dy in [0, 0.23, 0.274]:
        quad(
            "Jet",
            [
                (x, y + dy, z),
                (x + 2.5, t + dy, z),
                (x + 2.5, t + 0.023 + dy, z),
                (x, y + 0.023 + dy, z),
            ],
            (0, 0, 1),
        )
write("lamp")
for i in range(6):
    box("Silver", i * 1.87, 0.538, 0, 0.064, 0.848, 0.064)
for y in [0.43, 0.94]:
    box("Silver", 4.675, y, 0, 9.38, 0.042, 0.042)
write("rail")
box("Grit", 0, 3.27, 0, 0.183, 6.54, 0.183)
box("Silver", 0, 6.27, 3.9, 0.151, 0.15, 8)
for z in [3.05, 6.8]:
    box("Jet", 0, 5.926, z, 0.384, 0.647, 1.705)
    for j in [-1, 1]:
        for i in range(3):
            box(
                ["Jet", "Jet", "Signal"][i],
                j * 0.208,
                5.947,
                z - 0.48 + i * 0.48,
                0.075,
                0.237,
                0.244,
            )
write("lightbar")
box("Tile", 0, 0.002, 0, 67.8, 0.203, 67.8)
box("Concrete", 0, 0.011, 0, 68, 0.14, 68)
write("sidewalk")
for x in [-1, 1]:
    box("Amber", x, 0.48, 0, 0.094, 0.939, 0.094)
box("Jet", 0, 0.56, 0, 2.22, 0.471, 0.114)
for j in range(-4, 5):
    box("Sodium", j * 0.24, 0.56, 0.066, 0.113, 0.335, 0.046)
write("fence")
box("Room", 0, 49, 0, 28, 98, 32)
box("Jet", 0, 99, 0, 28.4, 2, 32.4)
for x in [-14, 14]:
    box("Strip", x, 94, 0, 0.22, 0.16, 32.43)
box("Silver", 0, 106, 0, 0.3, 13, 0.3)
box("Ruby", 0, 112.54, 0, 0.59, 0.76, 0.59)
write("tower")


E = {}


def obj(name, p=(0, 0, 0), yaw=0, id=None, **kw):
    E[id or "e" + str(len(E))] = dict(
        kind="model", asset=name, at=list(p), rot=[0, yaw, 0], **kw
    )


def light(p, c, r, power, id=None, angle=0):
    E[id or "l" + str(len(E))] = dict(
        kind="spot" if angle else "light",
        at=list(p),
        color="#" + c,
        range=r,
        energy=power,
        **(dict(angle=angle) if angle else {})
    )


obj("road", shadow=False)
for u in range(-3, 3):
    for v in range(-3, 1):
        cx = 84 * u + 42
        cz = 84 * v + 42
        obj("sidewalk", (cx, 0, cz), shadow=False)
        for side in range(4):
            sn = [0, 1, 0, -1][side]
            cs = [1, 0, -1, 0][side]

            def point(x, z, y=0):
                return [cx + cs * x + sn * z, y, cz + cs * z - sn * x]

            rot = side * 90
            for k, x in enumerate([-22.5, -7.5, 7.5, 22.5]):
                h = random.randrange(16)
                if u == 0 and v == 0 and side == 3:
                    h = [1, 6, 3, 9][k]
                obj("house" + str(h), point(x, 30 + 0.14 * (side % 2)), rot, far=238)
                if k % 2:
                    light(
                        point(x, 31.5, 2.69),
                        ["ffd496", "57d6ff", "ff5246", "ff9962"][h % 4],
                        9,
                        2.23,
                    )
            for x in [-15, 15]:
                obj("lamp", point(x, 33.4), rot, far=194)
                light(point(x, 36.24, 7.2), "ffba72", 15.4, 3.84)
                obj("rail", point(x + 1, 33.62), rot, far=96)
            obj("lightbar", point(-31.5, 33.64), rot, far=127)
            if (u + v + side) % 3 == 0:
                obj(
                    "tower",
                    point(0, 0),
                    rot,
                    scale=[1, random.uniform(0.51, 1.64), 1],
                    far=303,
                )
for name, hexv in [
    ("Sea", "126773"),
    ("Cyan", "205783"),
    ("Oxide", "9e3829"),
    ("Rust", "b0471d"),
    ("White", "a6adab"),
    ("Gold", "dd7a17"),
]:
    surface(name, hexv, 0.25, 0.48)


def beam(m, p, q, r):
    p, q = np.array(p), np.array(q)
    direction = (q - p) / np.linalg.norm(q - p)
    u = np.cross(direction, [0, 1, 0] if abs(direction[1]) < 0.96 else [0, 0, 1])
    u /= np.linalg.norm(u)
    v = np.cross(u, direction)
    a = u * r
    b = v * r
    for t, s, n in [(a, b, u), (-a, b, -u), (b, a, v), (-b, a, -v)]:
        quad(m, [p + t + s, p + t - s, q + t - s, q + t + s], n)


def cargo(x, y, z, m):
    box(m, x, y + 1.31, z, 12, 2.6, 2.42)
    for i in range(36):
        for s in [-1, 1]:
            box(m, x - 5.8 + i * 0.33, y + 1.35, z + 1.218 * s, 0.156, 2.27, 0.095)
    for k in [-1, 1]:
        for b in [-1, 1]:
            box("Grit", x + 6.051 * k, y + 1.32, z + 0.44 * b, 0.073, 2.43, 0.05)
            box("White", x + 6.074 * k, y + 1.311, z + 0.93 * b, 0.061, 2.47, 0.05)
        for dy in [0.1, 2.54]:
            box(m, x, y + dy, z + k * 1.25, 12.15, 0.156, 0.126)
    box("White", x - 4.852, y + 2.012, z + 1.29, 1.27, 0.5, 0.024)
    for i in range(6):
        box("Jet", x - 5.29 + i * 0.164, y + 2.021, z + 1.309, 0.06, 0.344, 0.017)


for k in range(3):
    cargo(0, 0.1, 0, ["Sea", "Oxide", "Cyan"][k])
    cargo(0, 2.71, 0, ["Rust", "White", "Gold"][k])
    write("stack" + str(k))
# Harbour gantry with parallel booms, cable stays, rail trucks and cabin
for s in [-1, 1]:
    z = s * 5
    for b in [-1, 1]:
        x = b * 10.6
        box("Grit", x, 1.15, z, 6, 2, 1.55)
        beam("Rust", (x, 1, z), (x * 0.63, 25, z), 0.74)
        beam("Gold", (x, 1, z), (-x * 0.63, 25, z), 0.18)
        box("White", x, 2.34, z, 5.42, 0.42, 1.68)
        box("Rust", x * 0.63, 23.83, 0, 1.32, 1.4, 11.4)
    beam("Rust", (-6.66, 24, z), (1, 42, z), 0.55)
    beam("Rust", (6.66, 24, z), (1, 42, z), 0.55)
    for x in [-16, -8, 17, 31]:
        beam("Jet", (1, 42, z), (x, 26, z), 0.083)
    box("Ruby", 1, 42.4, z, 0.58, 0.57, 0.57)
    for y in [23.9, 26.17]:
        box("Gold", 7, y, z, 52, 0.49, 0.684)
    for i in range(26):
        x = -19 + i * 2
        beam("Rust", (x, 24 if i % 2 else 26, z), (x + 2, 26 if i % 2 else 24, z), 0.13)
    for i in range(9):
        box("Sodium", -15 + i * 5, 23.562, z, 0.727, 0.226, 0.647)
    for x in [15, 17]:
        beam("Grit", (x, 24, s * 2.8), (x, 11, s * 2.8), 0.053)
box("Gold", 16, 10.74, 0, 3.1, 1.086, 6.411)
box("White", -13, 28, 0, 8, 4.78, 10)
box("Room", -13, 28.21, 0, 8.103, 1.96, 10.137)
box("Silver", 9, 22, 3.86, 3.43, 3.19, 3.48)
box("Room", 9, 22.24, 3.86, 3.58, 1.21, 3.61)
box("Strip", 9, 20.48, 3.86, 3.6, 0.1, 3.65)
write("gantry")
box("Grit", 0, 5, 0, 54, 10, 32)
for k in [-1, 1]:
    beam("Silver", (-28, 10, k * 16), (0, 14, k * 16), 0.43)
    beam("Silver", (28, 10, k * 16), (0, 14, k * 16), 0.43)
    for dx in [-18, 0, 18]:
        box("Jet", dx, 3.7, k * 16.074, 12, 7.43, 0.18)
        for i in range(24):
            box("Silver", dx, 0.46 + i * 0.279, k * 16.209, 11.9, 0.195, 0.1)
        box("Sodium", dx, 8.34, k * 16.43, 3.47, 0.149, 0.48)
    quad(
        "Concrete",
        [(-28, 10, -16 * k), (0, 14, -16 * k), (0, 14, 16 * k), (-28, 10, 16 * k)],
        (-0.14, 0.99, 0),
    )
quad(
    "Concrete",
    [(28, 10, -16), (0, 14, -16), (0, 14, 16), (28, 10, 16)],
    (0.14, 0.99, 0),
)
write("depot")
for k in range(-3, 3):
    for r in [1, 2]:
        x = k * 84 + 42
        z = r * 84 + 42
        obj("sidewalk", (x, 0, z), shadow=False)
        obj("gantry", (x, 0, z + 4), 180 if (r + k) % 2 else 0, far=289)
        if r == 2:
            obj("depot", (x, 0, z + 11), far=225)
        for s in [-1, 1]:
            for i in range(-2, 3):
                dx = i * 12.35
                obj("stack" + str((i + k + r) % 3), (x + dx, 0, z + s * 28.45), far=150)
                if (i + k) % 3 == 0:
                    obj(
                        "stack" + str((i + 1) % 3),
                        (x + dx, 5.22, z + s * 28.45),
                        far=144,
                    )
                if (i + k + r) % 3:
                    obj(
                        "stack" + str((i + 2) % 3),
                        (x + 28 * s, 0, z + i * 11.81),
                        90,
                        far=150,
                    )
            for i in [-16, 16]:
                obj("lamp", (x + i, 0, z + s * 33.42), 180 if s < 0 else 0, far=143)
                light((x + i, 7.1, z + s * 36), "ffab55", 16, 4.45)
            for dx in range(-3, 4):
                obj(
                    "fence",
                    (x + dx * 8.65, 0, z + s * 30.2),
                    180 if s < 0 else 0,
                    far=102,
                )
# Distant skyline, which encloses all seven streets.
for s in [-1, 1]:
    for i in range(-3, 4):
        obj(
            "tower",
            (84 * i, 0, s * 281),
            scale=[1.5, 0.58 + 0.21 * ((i + s) % 5), 1],
            far=478,
        )
        obj(
            "tower",
            (s * 281, 0, 84 * i),
            scale=[1, 0.73 + 0.23 * ((i - s) % 4), 1.5],
            far=478,
        )


for s in [-1, 1]:
    for i in range(-3, 4):
        for x in range(-3, 4):
            obj(
                "fence",
                (
                    (x * 2.17, 0, s * 257 + i * 0)
                    if i == 0
                    else (84 * i + x * 2.17, 0, s * 257)
                ),
                180 if s > 0 else 0,
                far=94,
            )
            obj("fence", (s * 257, 0, 84 * i + x * 2.17), -90 * s, far=94)
    for x in range(-9, 10):
        for p in [(x * 32, 0, s * 293), (s * 293, 0, x * 32)]:
            obj("tower", p, scale=[1, random.uniform(0.42, 1.68), 1], far=323)
obj("actor", (4.25, 0, 32.5), 180, "hero", clip="Idle")
for i in range(25):
    id = "car" + str(i)
    obj(
        "ember" if not i else "police" if i == 24 else "silver" if i % 3 else "taxi",
        (5.95, 0, 29.8),
        0,
        id,
        far=114 if i else 300,
    )
    for k in range(4):
        obj("wheel", id=id + "w" + str(k), far=71)
    if i in [0, 24]:
        for s in [1, -1]:
            light([0, 0, 0], "ddf5ff", 24, 4.78, id + "head" + str(s), 25)
            light([0, 0, 0], "ff1610", 3.6, 2.13, id + "tail" + str(s))
for s in [-1, 1]:
    E["beacon" + str(s)] = dict(
        kind="box",
        mat="bind_LampRed" if s < 0 else "bind_LampBlue",
        size=[0.51, 0.098, 0.3],
    )
    light([0, 0, 0], "ff0536" if s < 0 else "1565ff", 11, 7.8, "flash" + str(s))
for i in range(22):
    obj(
        "local" + str(i % 3),
        id="ped" + str(i),
        clip="Walk",
        scale=[0.95, 0.95 + 0.034 * (i % 4), 0.95],
        far=57,
    )
E["caseBox"] = dict(kind="box", mat="bind_Jet", size=[0.77, 0.54, 0.53])
E["caseLine"] = dict(kind="box", mat="bind_Pad", size=[0.796, 0.068, 0.556])
light([0, 0, 0], "ff9c3a", 4, 2.5, "caseLight")
assets = {
    p.stem: "assets/" + p.name
    for p in sorted(out.iterdir())
    if p.suffix in (".glb", ".png", ".jpg", ".wav")
    and p.stem not in ["bind", "count", "go", "split"]
}
world = dict(
    spawn=[4.12, 0, 32.63],
    look=[-9.5, -3.5],
    environment="evening",
    ibl=0.51,
    sun=[0.4, 0.69, -0.76],
    energy=0.39,
    ambient="#a8caff",
    fill=0.61,
    sunlight="#ffe7cf",
    horizon="#fbb477",
    zenith="#1a3450",
    shadows=True,
    mist="#445a70",
    fog=0.0073,
    scatter=0.014,
    volume=0,
    exposure=0.94,
    bloom=0.41,
    contrast=1.071,
    saturation=1.022,
    far=324,
)
world["afterglow"] = True
project = dict(
    format=1,
    title="잔광   /   AFTERGLOW",
    world=world,
    hud={"chapter": "AFTERGLOW"},
    assets=assets,
    entities=E,
    materials=materials,
    state={},
    rules={},
    cells={},
    prefabs={},
    bindings={k: "key" + k for k in "CMFQTH"},
)
(A.parent / "project.json").write_text(
    json.dumps(project, ensure_ascii=False, indent=1), encoding="utf8"
)
