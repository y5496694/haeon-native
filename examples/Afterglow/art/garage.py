"""Haeon / Afterglow. Blender 4.5, run in background. Game coordinates in metres."""

import bpy, bmesh, math, os, random
from math import *
from pathlib import Path
from mathutils import Vector as V

A = Path(__file__).resolve().parent
out = A.parent / "assets"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0


def cv(p):
    return (p[0], -p[2], p[1])


def mat(name, c, metal=0, r=0.45, glow=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    col = [(v / 255) ** 2.2 for v in bytes.fromhex(c)] + [1]
    b.inputs["Base Color"].default_value = col
    m.diffuse_color = col
    b.inputs["Roughness"].default_value = r
    b.inputs["Metallic"].default_value = metal
    if glow:
        b.inputs["Emission Color"].default_value = col
        b.inputs["Emission Strength"].default_value = 1
    return m


def start():
    global vs, fs, props, weights, j
    vs = []
    fs = []
    props = []
    weights = []
    j = ""


def geom(m, v, f, s=True):
    k = len(vs)
    vs.extend(map(cv, v))
    weights.extend([j] * len(v))
    fs.extend([tuple(i + k for i in a) for a in f])
    props.extend([(m, s)] * len(f))


def loft(m, rows, s=True, closed=True, caps=True):
    n = len(rows[0])
    k = n * (len(rows) - 1)
    f = [
        (u * n + i, u * n + (i + 1) % n, u * n + (i + 1) % n + n, u * n + i + n)
        for u in range(len(rows) - 1)
        for i in range(n if closed else n - 1)
    ]
    if caps:
        f += [tuple(reversed(range(n))), tuple(range(k, k + n))]
    geom(m, sum(rows, []), f, s)


def box(m, p, d, rot=0):
    a, b, c = d
    loft(
        m,
        [
            [
                V(p)
                + V(
                    (
                        x * a / 2,
                        y * b / 2 * cos(rot) - z * c / 2 * sin(rot),
                        y * b / 2 * sin(rot) + z * c / 2 * cos(rot),
                    )
                )
                for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]
            for z in [-1, 1]
        ],
        False,
    )


def ring(p, n, r, h, ax=1, exp=1):
    def power(t):
        return copysign(abs(t) ** exp, t)

    def v(t):
        a = r * power(cos(t))
        b = h * power(sin(t))
        return V(p) + V([(0, a, b), (a, 0, b), (a, b, 0)][ax])

    return [v(tau * i / n) for i in range(n)]


def egg(m, p, d, n=16, ex=1):
    loft(
        m,
        [
            ring(
                V(p) + V((0, d[1] * sin(a), 0)), n, d[0] * cos(a), d[2] * cos(a), 1, ex
            )
            for a in [pi * (i / 10 - 0.5) * 0.98 for i in range(11)]
        ],
    )


def tube(m, pts, r, n=8):
    rows = []
    for i, p in enumerate(pts):
        t = (V(pts[min(i + 1, len(pts) - 1)]) - V(pts[max(i - 1, 0)])).normalized()
        a = t.cross(V((1, 0, 0) if abs(t.x) < 0.91 else (0, 0, 1))).normalized() * r
        b = t.cross(a)
        rows.append(
            [V(p) + a * cos(i * tau / n) + b * sin(i * tau / n) for i in range(n)]
        )
    loft(m, rows)


def finish(name, rig=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vs, [], fs)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mats = list(dict.fromkeys(a[0] for a in props))
    for m in mats:
        mesh.materials.append(m)
    for face, (m, s) in zip(mesh.polygons, props):
        face.material_index = mats.index(m)
        face.use_smooth = s
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    if rig:
        obj.parent = rig
        obj.modifiers.new("Skin", "ARMATURE").object = rig
        for bone in set(weights):
            obj.vertex_groups.new(name=bone).add(
                [i for i, g in enumerate(weights) if g == bone], 1, "REPLACE"
            )
    return obj


def export(name, *objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=str(out / (name + ".glb")),
        use_selection=True,
        export_animations=False,
        export_def_bones=False,
        export_format="GLB",
        export_yup=True,
    )


black = mat("Obsidian", "14171d", 0.32, 0.27)
tire = mat("Rubber", "202126", 0, 0.67)
alloy = mat("Alloy", "acb6bf", 0.89, 0.24)
dark = mat("Forged", "465061", 0.85, 0.29)
red = mat("RedLED", "ff1521", 0.1, 0.16, True)
white = mat("Beam", "d9f8ff", 0.1, 0.14, True)
orange = mat("Indicator", "ff760a", 0.1, 0.18, True)
glass = mat("CoatGlass", "152536", 0.6, 0.105)
paint = mat("CoatEmber", "f34318", 0.51, 0.22)
start()
# compound tyre, rolled machined rim, drilled rotor, directional Y spokes
for m, profile in [
    (
        tire,
        [
            (-0.15, 0.24),
            (-0.15, 0.3),
            (-0.128, 0.346),
            (-0.095, 0.358),
            (0.096, 0.358),
            (0.127, 0.35),
            (0.144, 0.31),
            (0.145, 0.25),
            (0.136, 0.235),
        ],
    ),
    (
        alloy,
        [(0.118, 0.231), (0.145, 0.231), (0.148, 0.247), (0.142, 0.253), (0.13, 0.253)],
    ),
    (black, [(-0.118, 0.236), (0.14, 0.237)]),
    (dark, [(0.058, 0.196), (0.073, 0.198)]),
    (alloy, [(0.127, 0.057), (0.151, 0.052)]),
]:
    loft(
        m,
        [ring((x, 0, 0), 56, r, r, 0) for x, r in profile],
        True,
        True,
        m in [dark, alloy] and len(profile) == 2,
    )
for i in range(10):
    a = i * tau / 10

    def pt(x, r, b):
        return (x, r * cos(a + b), r * sin(a + b))

    for s in [-1, 1]:
        tube(
            alloy if s > 0 else dark,
            [pt(0.147, 0.04, 0), pt(0.121, 0.131, 0.02), pt(0.146, 0.239, 0.09 * s)],
            0.011,
            5,
        )
    for k in range(3):
        tube(black, [pt(0.074, 0.179, 0.17 * k), pt(0.076, 0.179, 0.17 * k)], 0.006, 6)
    if i % 2 == 0:
        tube(black, [pt(0.15, 0.037, 0), pt(0.16, 0.037, 0)], 0.009, 6)
box(paint, (0.091, 0.019, 0.164), (0.05, 0.178, 0.055))
wheel = finish("R19")
export("wheel", wheel)
start()
# fastback body. Stations are z, half beam, shoulder height and deck.
stations = [
    (-2.31, 0.68, 0.51, 0.54),
    (-2.25, 0.88, 0.58, 0.6),
    (-2.1, 0.967, 0.67, 0.65),
    (-1.82, 0.995, 0.788, 0.72),
    (-1.44, 1, 0.845, 0.761),
    (-1.07, 0.97, 0.82, 0.8),
    (-0.82, 0.958, 0.792, 0.824),
    (-0.5, 0.946, 0.781, 0.829),
    (0.18, 0.95, 0.804, 0.853),
    (0.72, 0.979, 0.863, 0.895),
    (1.1, 1.02, 0.93, 0.927),
    (1.47, 1.035, 0.94, 0.928),
    (1.85, 1.006, 0.9, 0.914),
    (2.14, 0.97, 0.871, 0.903),
    (2.235, 0.905, 0.85, 0.885),
]


def sample(z):
    for (a, *p), (b, *q) in zip(stations, stations[1:]):
        if a <= z <= b:
            return [x + (y - x) * (z - a) / (b - a) for x, y in zip(p, q)]
    return stations[-1][1:]


def boundary(z):
    w, h, deck = sample(z)
    d = min(abs(z + 1.44), abs(z - 1.44))
    low = 0.15 if d > 0.404 else 0.352 + sqrt(max(0, 0.405**2 - d * d))
    return w, h, deck, low


zs = sorted(
    set(
        [z for z, *_ in stations]
        + [
            c + s * x
            for c in [-1.44, 1.44]
            for s in (-1, 1)
            for x in [
                0.41,
                0.404,
                0.4,
                0.391,
                0.37,
                0.34,
                0.3,
                0.25,
                0.19,
                0.12,
                0.06,
                0,
            ]
        ]
    )
)
rows = []
for z in zs:
    w, h, k, l = boundary(z)
    half = [
        (0.69, 0.143),
        (0.76, l),
        (0.982 * w, l),
        (0.992 * w, l + 0.018),
        (0.978 * w, l + (h - l) * 0.34),
        (w * 0.994, l + (h - l) * 0.71),
        (w, h - 0.026),
        (0.993 * w, h),
        (0.955 * w, h + 0.012),
        (0.882 * w, h + 0.006),
        (0.734 * w, k - 0.011),
        (0.68 * w, k + 0.001),
        (0.39 * w, k + 0.008),
    ]
    rows.append(
        [
            (x, y, z)
            for x, y in half + [(0, k + 0.015)] + [(-x, y) for x, y in half[::-1]]
        ]
    )
loft(paint, rows, True, True, False)
for r in [rows[0], rows[-1]]:
    geom(paint, r, [tuple(range(len(r)))], False)
# cabin glazing, pillars, painted roof
roof = [
    (-0.93, 0.865, 0.797, 0.821, 0.82),
    (-0.78, 0.883, 0.81, 0.787, 0.943),
    (-0.28, 0.866, 0.825, 0.69, 1.242),
    (-0.11, 0.86, 0.829, 0.684, 1.309),
    (0.17, 0.855, 0.84, 0.685, 1.342),
    (0.53, 0.85, 0.865, 0.68, 1.326),
    (0.723, 0.842, 0.891, 0.678, 1.282),
    (1.18, 0.82, 0.916, 0.674, 1.105),
    (1.62, 0.764, 0.916, 0.653, 0.944),
]
rows = []
for z, w, y, u, h in roof:
    rows.append(
        [
            (x, a, z)
            for x, a in [
                (-w, y),
                (-u - 0.014, h - 0.032),
                (-u, h),
                (-0.8 * u, h + 0.024),
                (0, h + 0.042),
                (0.8 * u, h + 0.024),
                (u, h),
                (u + 0.014, h - 0.032),
                (w, y),
            ]
        ]
    )
loft(glass, rows, True, False, False)
loft(
    paint,
    [[(x, y + 0.009, z) for x, y, z in row[2:-2]] for row in rows[3:7]],
    True,
    False,
    False,
)
for s in [-1, 1]:
    for ix, m, r in [(2, paint, 0.033), (1, black, 0.018), (0, black, 0.016)]:
        tube(m, [row[ix if s == -1 else -ix - 1] for row in rows], r)
    for z, w, y, u, h in (roof[5], roof[7]):
        tube(black, [(s * w, y, z), (s * u, h, z)], 0.029)
    for center in [-1.44, 1.44]:
        tube(
            black,
            [
                (s * (boundary(z)[0] * 0.991), boundary(z)[3], z)
                for z in zs
                if abs(z - center) < 0.4051
            ],
            0.016,
        )
        box(black, (s * 0.756, 0.369, center), (0.052, 0.47, 0.71))
    box(black, (s * 0.928, 0.145, 0), (0.121, 0.079, 2.13))
    tube(black, [(s * 0.881, 0.848, -0.591), (s * 0.986, 0.885, -0.542)], 0.028)
    egg(paint, (s * 1.046, 0.903, -0.531), (0.119, 0.059, 0.104))
    egg(black, (s * 1.046, 0.899, -0.49), (0.116, 0.052, 0.081))
    tube(
        black,
        [
            (s * 0.949, 0.76, -0.864),
            (s * 0.934, 0.31, -0.778),
            (s * 0.942, 0.23, 0.679),
            (s * 0.975, 0.37, 0.805),
            (s * 0.987, 0.809, 0.733),
        ],
        0.006,
    )
    box(black, (s * 0.976, 0.738, 0.556), (0.022, 0.031, 0.173))
    # LED optics
    for k in range(2):
        tube(
            white,
            [
                (s * 0.47, 0.53 + k * 0.035, -2.314),
                (s * 0.69, 0.54 + k * 0.035, -2.314),
                (s * 0.908, 0.61 + k * 0.035, -2.19),
                (s * 0.966, 0.679 + k * 0.035, -2.043),
            ],
            0.014,
        )
    box(black, (s * 0.605, 0.337, -2.309), (0.361, 0.176, 0.061))
    for n in range(5):
        box(dark, (s * 0.605, 0.27 + n * 0.029, -2.342), (0.346, 0.012, 0.008))
    for n in range(2):
        x = s * (0.635 + n * 0.133)
        for m, r, z in [(alloy, 0.061, 2.305), (black, 0.052, 2.312)]:
            tube(m, [(x, 0.264, 2.19), (x, 0.264, z)], r, 24)
box(black, (0, 0.309, -2.305), (0.785, 0.223, 0.046))
box(black, (0, 0.137, -2.229), (1.83, 0.054, 0.26))
box(black, (0, 0.68, 2.238), (1.8, 0.212, 0.035))
box(black, (0, 0.25, 2.225), (1.82, 0.231, 0.117))
for x in range(-4, 5):
    box(black, (x * 0.126, 0.15, 2.234), (0.02, 0.146, 0.201))
for y in [0.709, 0.748]:
    tube(
        red,
        [
            (x, y - 0.035 * abs(x) ** 4, z)
            for x, z in [
                (-0.992, 1.99),
                (-0.965, 2.16),
                (-0.885, 2.265),
                (0, 2.266),
                (0.885, 2.265),
                (0.965, 2.16),
                (0.992, 1.99),
            ]
        ],
        0.012,
    )
for s in [-1, 1]:
    for i in range(7):
        box(red, (s * (0.53 + i * 0.049), 0.637, 2.265), (0.025, 0.064, 0.01))
    box(orange, (s * 0.852, 0.31, 2.29), (0.09, 0.018, 0.013))
box(black, (0, 0.916, 2.157), (1.868, 0.041, 0.13))
box(paint, (0, 0.94, 2.171), (1.87, 0.015, 0.13))
box(black, (0, 0.464, 2.253), (0.548, 0.15, 0.018))
box(alloy, (0, 0.467, 2.264), (0.486, 0.114, 0.012))
# Embossed plate and rear marque
for i, digit in enumerate([0, 7, 1, 9, 9, 6]):
    x = (i - 2.5) * 0.064 + (0.012 if i >= 2 else -0.012)
    for k in [
        "abcdef",
        "bc",
        "abdeg",
        "abcdg",
        "bcfg",
        "acdfg",
        "acdefg",
        "abc",
        "abcdefg",
        "abcdfg",
    ][digit]:
        u, v = {
            "a": (0, 1),
            "b": (1, 0.5),
            "c": (1, -0.5),
            "d": (0, -1),
            "e": (-1, -0.5),
            "f": (-1, 0.5),
            "g": (0, 0),
        }[k]
        box(
            black,
            (x + 0.019 * u, 0.467 + 0.037 * v, 2.273),
            (0.009 if u else 0.04, 0.037 if u else 0.009, 0.006),
        )
box(black, (-0.069, 0.467, 2.273), (0.019, 0.009, 0.006))
for i in range(6):
    box(alloy, ((i - 2.5) * 0.06, 0.636, 2.268), (0.035, 0.019, 0.009))
car = finish("Ember GT")
export("ember", car)
for name, c in [("Silver", "99a6b1"), ("Police", "14233b"), ("Taxi", "ffac13")]:
    ob = car.copy()
    ob.data = car.data.copy()
    bpy.context.collection.objects.link(ob)
    ob.data.materials[ob.data.materials.find(paint.name)] = mat(
        "Coat" + name, c, 0.48, 0.25
    )
    export(name.lower(), ob)
    bpy.data.objects.remove(ob, do_unlink=True)
for i, (x, z) in enumerate([(s * 0.872, z) for s in [-1, 1] for z in [-1.44, 1.44]]):
    ob = wheel if i == 0 else wheel.copy()
    if i:
        bpy.context.collection.objects.link(ob)
    ob.location = cv((x, 0.36, z))
    ob.rotation_euler.z = pi if x < 0 else 0
bpy.ops.wm.save_as_mainfile(filepath=str(A / "Ember_GT.blend"))


bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
arm = bpy.data.armatures.new("Haeon")
rig = bpy.data.objects.new("Courier", arm)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")


def joint(n, p, parent=None):
    b = arm.edit_bones.new(n)
    b.head = cv(p)
    b.tail = V(b.head) + V((0, 0, 0.055))
    if parent:
        b.parent = arm.edit_bones[parent]


joint("Voyager", (0, 0.936, 0))
joint("Spine", (0, 1.055, 0), "Voyager")
joint("Thorax", (0, 1.266, 0), "Spine")
joint("Neck", (0, 1.467, 0), "Thorax")
joint("Head", (0, 1.54, 0), "Neck")
for s in [-1, 1]:
    a = str(s)
    joint("Thigh" + a, (0.097 * s, 0.931, 0), "Voyager")
    joint("Knee" + a, (0.097 * s, 0.51, 0.012), "Thigh" + a)
    joint("Ankle" + a, (0.097 * s, 0.088, 0), "Knee" + a)
    joint("Clavicle" + a, (0.06 * s, 1.414, 0), "Thorax")
    joint("Arm" + a, (0.192 * s, 1.4, 0), "Clavicle" + a)
    joint("Elbow" + a, (0.486 * s, 1.4, 0), "Arm" + a)
    joint("Wrist" + a, (0.749 * s, 1.4, 0), "Elbow" + a)
bpy.ops.object.mode_set(mode="OBJECT")
start()
coat = mat("Shell", "26323e", 0.08, 0.48)
cloth = mat("Twill", "1c212a", 0, 0.78)
stitch = mat("Piping", "88949b", 0.21, 0.38)
stripe = mat("Flare", "ff5a14", 0, 0.37)
sole = mat("Sole", "848487", 0, 0.59)
visor = mat("CoatVisor", "503220", 0.81, 0.11)


def body(m, rings):
    loft(m, [ring((x, y, z), 20, w, r, 1, 0.79) for x, y, z, w, r in rings])


j = "Voyager"
body(
    cloth,
    [
        (0, 0.848, 0, 0.15, 0.108),
        (0, 0.93, -0.014, 0.187, 0.137),
        (0, 1.04, 0, 0.164, 0.11),
    ],
)
j = "Spine"
body(
    coat,
    [
        (0, 0.974, 0, 0.19, 0.133),
        (0, 0.99, 0, 0.195, 0.142),
        (0, 1.02, 0, 0.188, 0.135),
        (0, 1.04, 0, 0.205, 0.156),
        (0, 1.07, 0, 0.21, 0.149),
        (0, 1.1, 0, 0.198, 0.151),
        (0, 1.15, 0, 0.194, 0.137),
        (0, 1.26, 0, 0.211, 0.15),
        (0, 1.34, 0, 0.213, 0.149),
    ],
)
j = "Thorax"
body(
    coat,
    [
        (0, 1.193, 0, 0.206, 0.15),
        (0, 1.29, 0, 0.22, 0.16),
        (0, 1.383, 0, 0.236, 0.155),
        (0, 1.436, 0, 0.217, 0.134),
        (0, 1.47, 0, 0.109, 0.102),
    ],
)
body(
    black,
    [
        (0, 1.426, 0, 0.156, 0.14),
        (0, 1.502, 0, 0.112, 0.115),
        (0, 1.523, 0, 0.121, 0.115),
    ],
)
# folded hood and vented messenger bag
egg(coat, (0, 1.423, -0.111), (0.178, 0.101, 0.096), 24)
egg(black, (0, 1.25, -0.159), (0.169, 0.196, 0.094), 20, 0.46)
body(
    cloth,
    [
        (0, 1.089, -0.171, 0.132, 0.059),
        (0, 1.123, -0.17, 0.158, 0.085),
        (0, 1.335, -0.169, 0.154, 0.08),
        (0, 1.378, -0.169, 0.12, 0.061),
    ],
)
for s in [-1, 1]:
    tube(
        black,
        [
            (s * 0.117, 1.086, -0.18),
            (s * 0.158, 1.22, -0.138),
            (s * 0.128, 1.457, -0.064),
            (s * 0.135, 1.46, 0.06),
            (s * 0.143, 1.32, 0.148),
            (s * 0.17, 1.149, 0.109),
        ],
        0.025,
    )
    box(black, (s * 0.129, 1.205, -0.247), (0.024, 0.153, 0.016))
    box(stitch, (s * 0.129, 1.18, -0.255), (0.023, 0.023, 0.005))
for y in [1.153, 1.219, 1.284]:
    box(coat, (0, y, -0.257), (0.214, 0.018, 0.006))
for i in range(3):
    tube(
        stripe,
        [(-0.068 + i * 0.038, 1.299, -0.258), (-0.031 + i * 0.038, 1.346, -0.255)],
        0.01,
    )
tube(black, [(0, 1.01, 0.148), (0, 1.3, 0.164), (0, 1.432, 0.129)], 0.009)
j = "Neck"
egg(cloth, (0, 1.514, 0), (0.078, 0.091, 0.084))
j = "Head"
body(
    black,
    [
        (0, 1.512, 0.032, 0.084, 0.113),
        (0, 1.554, 0.014, 0.116, 0.144),
        (0, 1.628, 0, 0.128, 0.148),
        (0, 1.713, -0.007, 0.125, 0.139),
        (0, 1.764, -0.016, 0.108, 0.112),
        (0, 1.798, -0.01, 0.067, 0.077),
        (0, 1.807, 0, 0.029, 0.038),
    ],
)
egg(visor, (0, 1.668, 0.061), (0.13, 0.08, 0.119), 32, 0.78)
tube(
    coat,
    [
        (-0.126, 1.632, 0),
        (-0.111, 1.613, 0.114),
        (-0.07, 1.578, 0.156),
        (0, 1.571, 0.169),
        (0.07, 1.578, 0.156),
        (0.111, 1.613, 0.114),
        (0.126, 1.632, 0),
    ],
    0.014,
)
for y in [1.594, 1.616]:
    box(dark, (0, y, -0.145), (0.127, 0.012, 0.013))
box(stripe, (0, 1.648, -0.149), (0.058, 0.014, 0.006))
for s in [-1, 1]:
    j = "Head"
    a = str(s)
    x = 0.097 * s
    tube(dark, [(s * 0.126, 1.669, 0.018), (s * 0.136, 1.669, 0.018)], 0.036, 18)
    j = "Thigh" + a
    body(
        cloth,
        [
            (x, 0.457, 0.01, 0.074, 0.075),
            (x, 0.52, 0.01, 0.081, 0.081),
            (x, 0.555, 0.005, 0.083, 0.088),
            (x, 0.59, 0, 0.08, 0.079),
            (x, 0.727, 0, 0.098, 0.1),
            (x, 0.844, 0, 0.104, 0.12),
            (x, 0.937, 0, 0.087, 0.109),
        ],
    )
    box(coat, (x * 1.925, 0.747, 0.0), (0.041, 0.148, 0.135))
    box(black, (x * 1.997, 0.795, 0.0), (0.038, 0.038, 0.142))
    j = "Knee" + a
    body(
        cloth,
        [
            (x, 0.137, 0, 0.059, 0.067),
            (x, 0.178, 0, 0.071, 0.077),
            (x, 0.199, 0, 0.062, 0.066),
            (x, 0.244, -0.008, 0.068, 0.074),
            (x, 0.357, -0.014, 0.076, 0.081),
            (x, 0.435, -0.006, 0.072, 0.074),
            (x, 0.514, 0.013, 0.078, 0.084),
            (x, 0.56, 0, 0.069, 0.071),
        ],
    )
    egg(coat, (x, 0.494, 0.059), (0.066, 0.083, 0.045))
    j = "Ankle" + a
    body(
        black,
        [
            (x, 0.019, 0.052, 0.077, 0.147),
            (x, 0.073, 0.052, 0.078, 0.149),
            (x, 0.103, 0.041, 0.069, 0.131),
            (x, 0.134, 0.011, 0.064, 0.086),
            (x, 0.197, 0, 0.061, 0.062),
        ],
    )
    body(sole, [(x, 0.004, 0.055, 0.077, 0.152), (x, 0.032, 0.055, 0.08, 0.155)])
    for i in range(4):
        box(dark, (x, 0.11 + i * 0.009, 0.125 - i * 0.014), (0.093, 0.011, 0.01))
    j = "Arm" + a

    def sleeve(m, rs):
        loft(m, [ring((s * t, 1.4, 0), 16, r, r * 0.96, 0, 0.9) for t, r in rs])

    sleeve(
        coat,
        [
            (0.125, 0.06),
            (0.17, 0.092),
            (0.21, 0.103),
            (0.246, 0.096),
            (0.287, 0.09),
            (0.31, 0.091),
            (0.332, 0.085),
            (0.402, 0.083),
            (0.451, 0.077),
            (0.475, 0.084),
            (0.518, 0.067),
        ],
    )
    sleeve(stripe if s < 0 else black, [(0.273, 0.096), (0.318, 0.093)])
    sleeve(stitch, [(0.324, 0.092), (0.337, 0.091)])
    j = "Elbow" + a
    sleeve(
        coat,
        [
            (0.448, 0.069),
            (0.487, 0.083),
            (0.512, 0.074),
            (0.531, 0.078),
            (0.577, 0.07),
            (0.63, 0.068),
            (0.678, 0.064),
            (0.692, 0.069),
            (0.71, 0.064),
            (0.736, 0.048),
        ],
    )
    sleeve(black, [(0.713, 0.06), (0.749, 0.051)])
    j = "Wrist" + a
    egg(black, (s * 0.795, 1.393, 0), (0.082, 0.046, 0.055))
    for i in range(4):
        tube(
            tire,
            [
                (s * 0.825, 1.397, (i - 1.5) * 0.022),
                (s * 0.881, 1.382, (i - 1.5) * 0.022),
                (s * 0.888, 1.349, (i - 1.5) * 0.022),
            ],
            0.012,
        )
    tube(
        black,
        [(s * 0.781, 1.38, 0.033), (s * 0.811, 1.34, 0.054), (s * 0.846, 1.334, 0.045)],
        0.019,
    )
actor = finish("Night Messenger", rig)
export("bind", actor, rig)
bpy.ops.wm.save_as_mainfile(filepath=str(A / "Courier.blend"))


# Distinct clothing, hood, hair and walk silhouettes for pedestrians
for kind in range(3):
    start()
    npc = actor.copy()
    npc.data = actor.data.copy()
    bpy.context.collection.objects.link(npc)
    bm = bmesh.new()
    bm.from_mesh(npc.data)
    delete = []
    for v in bm.verts:
        if v.co.z > 1.514 or (
            v.co.y > 0.158 and 1.068 < v.co.z < 1.373 and abs(v.co.x) < 0.19
        ):
            delete.append(v)
    bmesh.ops.delete(bm, geom=delete, context="VERTS")
    bm.to_mesh(npc.data)
    bm.free()
    for name, c in [
        ("Shell", ["be8734", "829ca5", "5d3734"]),
        ("Twill", ["374759", "252e3c", "352d2a"]),
        ("Flare", ["b58032", "839da2", "594547"]),
    ]:
        index = npc.data.materials.find(name)
        if index >= 0:
            npc.data.materials[index] = mat(name + str(kind), c[kind], 0.02, 0.71)
    j = "Head"
    skin = mat("Face" + str(kind), ["b5795a", "d19c76", "895748"][kind], 0, 0.66)
    egg(skin, (0, 1.632, 0.014), (0.087, 0.118, 0.101))
    egg(black, (0, 1.692, -0.016), (0.099, 0.091, 0.113))
    egg(skin, (0, 1.625, 0.111), (0.016, 0.024, 0.016))
    for side in (-1, 1):
        egg(skin, (side * 0.085, 1.622, 0), (0.016, 0.026, 0.014), 8)
        egg(black, (side * 0.037, 1.651, 0.106), (0.022, 0.006, 0.005), 8)
    if kind == 1:
        egg(black, (0, 1.57, -0.069), (0.117, 0.192, 0.091))
    if kind == 0:
        egg(cloth, (0, 1.704, 0.066), (0.109, 0.014, 0.116))
    if kind == 2:
        egg(coat, (0, 1.724, 0), (0.109, 0.092, 0.115))
    head = finish("Resident", rig)
    bpy.ops.object.select_all(action="DESELECT")
    head.select_set(True)
    npc.select_set(True)
    bpy.context.view_layer.objects.active = npc
    bpy.ops.object.join()
    export("local" + str(kind), npc, rig)
    bpy.data.objects.remove(npc, do_unlink=True)
