"""Haeon | Narae Horizon. Rebuild source collections with Blender --background --factory-startup --python art/marea.py.
Author in metres, local forward +Y. The exporter maps +Y to -Z in Haeon."""

import json
import math
import random
from math import atan2, cos, exp, pi, sin, sqrt, tau
from pathlib import Path

import bpy
from mathutils import Vector as V

root = Path(__file__).resolve().parents[1] / "examples/Marea"
art = root / "art"
assets = root / "assets"
for d in (art, assets):
    d.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
rng = random.Random(238801)


def mix(a, b, t):
    return a * (1 - t) + b * t


def limit(f):
    return min(1, max(0, f))


def color(rgb):
    return tuple((int(rgb[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1,)


mats = {}


def mat(k, rgb, metal=0, rough=0.55, emit=0):
    m = bpy.data.materials.new(k)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = m.diffuse_color = color(rgb)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = color(rgb)
        b.inputs["Emission Strength"].default_value = emit
    mats[k] = m


mat("Nappa", "2a2c32", 0.04, 0.73)
mat("Stitch", "ef9f49", 0.01, 0.51)
mat("Ghost", "049fbe", 0.3, 0.23, 0.36)
mat("GhostEdge", "67ffe1", 0.1, 0.3, 0.94)
mat("CoatSolar", "fd7406", 0.39, 0.19)
mat("CoatAmber", "eb5e08", 0.39, 0.26)
mat("CoatStripe", "171d24", 0.4, 0.24)
mat("CoatGlass", "08121e", 0.64, 0.109)
mat("CoatChrome", "a5b6bf", 0.84, 0.14)
mat("CoatPearl", "f8f0d7", 0.52, 0.27)
mat("Shadow", "0a0d11", 0.07, 0.97)
mat("Tire", "191c20", 0.03, 0.74)
mat("Carbon", "212731", 0.47, 0.37)
mat("Mid", "434951", 0.8, 0.32)
mat("Aluminum", "b2b8c0", 0.87, 0.23)
mat("Ceramic", "696b71", 0.54, 0.45)
mat("Gold", "ffc154", 0.6, 0.32)
mat("Red", "ff221a", 0.24, 0.24, 0.85)
mat("RedLED", "ff1406", 0.04, 0.15, 1)
mat("Lamp", "e5faff", 0.11, 0.15, 1)
mat("Cool", "02dbc8", 0.21, 0.24, 0.75)
mat("Plate", "eef1e9", 0.2, 0.35)
mat("Contact", "141115", 0, 1)
mat("Rubber", "272631", 0, 0.89)
mat("Asphalt", "49494c", 0.03, 0.67)
mat("Paint", "ece8d3", 0.01, 0.46)
mat("Jade", "009f9b", 0.08, 0.45)
mat("Barrier", "b6b9c0", 0.65, 0.29)
mat("Banner", "132037", 0.14, 0.48)
mat("Signal", "f73323", 0.13, 0.5)
mat("Lime", "e3fa42", 0.07, 0.33, 0.12)
mat("Stone", "a29e91", 0.0, 0.89)
mat("Cliff", "a59072", 0, 0.93)
mat("Ground", "a7904f", 0, 0.91)
mat("Grass", "787a3c", 0, 0.81)
mat("Chalk", "f8ecd5", 0.01, 0.7)
mat("Roof", "bc5932", 0.03, 0.84)
mat("Bay", "263b48", 0.31, 0.21)
mat("Cypress", "224431", 0, 0.81)
mat("Pine", "3b542a", 0, 0.8)
mat("Leaf", "697335", 0, 0.81)
mat("Bark", "604031", 0, 0.87)
mat("Sail", "fff5de", 0.12, 0.57)
mat("Hills", "516346", 0, 0.92)
mat("Ridge", "617278", 0.02, 0.96)
mat("Dune", "bcab81", 0.0, 0.94)
mat("Wine", "952839", 0.16, 0.44)
manifest = {}
Z = V((0, 0, 1))
X = V((1, 0, 0))
Y = V((0, 1, 0))


def unit(v):
    return V(v).normalized()


def car(x, y, z):
    return V((x, y, z))


def world(v):
    return [round(v[0], 5), round(v[2], 5), round(-v[1], 5)]


class Builder:
    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.ids = []
        self.smooth = []
        self.uv = []
        self.materials = {}
        self.col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(self.col)

    def point(self, p, uv=(0, 0)):
        self.verts.append(tuple(p))
        self.uv.append(uv)
        return len(self.verts) - 1

    def face(self, idx, k, smooth=False):
        self.faces.append(tuple(idx))
        self.ids.append(self.materials.setdefault(k, len(self.materials)))
        self.smooth.append(smooth)

    def quad(self, k, *pts):
        self.face([self.point(p, uv) for p, uv in zip(pts, [(0, 0), (1, 0), (1, 1), (0, 1)])], k)

    def grid(self, k, n, m, func, smooth=True, uv=None, flip=False):
        start = len(self.verts)
        for i in range(n + 1):
            for j in range(m + 1):
                u, v = i / n, j / m
                self.point(func(u, v), uv(u, v) if uv else (u, v))
        for i in range(n):
            for j in range(m):
                a = start + i * (m + 1) + j
                ids = (a, a + m + 1, a + m + 2, a + 1)
                self.face(
                    ids[::-1] if flip else ids,
                    k((i + 0.5) / n, (j + 0.5) / m) if callable(k) else k,
                    smooth,
                )

    def box(self, k, p, dim, x=X, y=Y, z=Z):
        p = V(p)
        x, y, z = x * (dim[0] * 0.5), y * (dim[1] * 0.5), z * (dim[2] * 0.5)
        r = [
            self.point(p + x * a + y * b + z * c)
            for c in (-1, 1)
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ]
        for indices in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.face([r[j] for j in indices], k)

    def rod(self, k, p, q, r, r2=None, n=10, ends=True):
        p, q = V(p), V(q)
        d = unit(q - p)
        x = unit(d.cross(Z if abs(d.z) < 0.97 else X))
        y = d.cross(x)
        a = len(self.verts)
        for t in [0, 1]:
            radius = r2 if t and r2 != None else r
            for i in range(n):
                self.point(mix(p, q, t) + (x * cos(tau * i / n) + y * sin(tau * i / n)) * radius)
        for i in range(n):
            j = (i + 1) % n
            self.face((a + i, a + j, a + j + n, a + i + n), k, True)
        if ends:
            self.face(range(a + n - 1, a - 1, -1), k)
            self.face(range(a + n, a + n + n), k)

    def tube(self, k, points, r, n=7):
        for p, q in zip(points, points[1:]):
            self.rod(k, p, q, r, None, n, False)

    def ellipse(self, k, p, scale, n=16, m=8):
        self.grid(
            k,
            n,
            m,
            lambda u, v: (
                V(p)
                + V(
                    (
                        scale[0] * cos(tau * u) * sin(pi * v),
                        scale[1] * sin(tau * u) * sin(pi * v),
                        -scale[2] * cos(pi * v),
                    )
                )
            ),
        )

    def text(self, k, text, p, h, rot=0, reverse=False):
        font = bpy.data.curves.new("Inscription", "FONT")
        font.body = text
        font.align_x = "CENTER"
        font.align_y = "CENTER"
        font.size = h
        font.space_character = 1.12
        font.resolution_u = 3
        font.extrude = h * 0.006
        obj = bpy.data.objects.new(text, font)
        self.col.objects.link(obj)
        obj.location = p
        obj.rotation_euler = (pi / 2, 0, rot + (pi if reverse else 0))
        font.materials.append(mats[k])
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.convert(target="MESH")
        obj.select_set(False)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        for k in self.materials:
            mesh.materials.append(mats[k])
        mesh.polygons.foreach_set("material_index", self.ids)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        if any(v != (0, 0) for v in self.uv):
            layer = mesh.uv_layers.new()
            layer.data.foreach_set("uv", [f for loop in mesh.loops for f in self.uv[loop.vertex_index]])
        obj = bpy.data.objects.new(self.name, mesh)
        self.col.objects.link(obj)
        bpy.ops.object.select_all(action="DESELECT")
        for ob in self.col.all_objects:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.gltf(
            filepath=str(assets / (self.name + ".glb")),
            export_format="GLB",
            use_selection=True,
            export_animations=False,
        )
        manifest[self.name] = dict(source="Marea.blend", collection=self.name)
        print(self.name, len(self.verts), flush=True)


def hermite(keys, x):
    i = 0
    while i < len(keys) - 2 and x > keys[i + 1][0]:
        i += 1
    a, b = keys[i], keys[i + 1]
    p, q = keys[max(0, i - 1)], keys[min(len(keys) - 1, i + 2)]
    gap = b[0] - a[0]
    t = limit((x - a[0]) / gap)
    return (
        a[1]
        + (b[1] - a[1]) * t * t * (3 - 2 * t)
        + gap * t * (1 - t) * ((b[1] - p[1]) * (1 - t) / (b[0] - p[0]) - (q[1] - a[1]) * t / (q[0] - a[0]))
    )


def body():
    b = Builder("Vento")
    paint = "CoatSolar"
    # Cross-sections form the haunches, doors, engine lid and front clamshell.
    widths = [
        (-2.31, 0.836),
        (-2.26, 0.922),
        (-2.09, 0.987),
        (-1.55, 1.034),
        (-1.25, 1.025),
        (-0.65, 0.957),
        (-0.13, 0.925),
        (0.65, 0.955),
        (1.42, 0.994),
        (1.87, 0.972),
        (2.18, 0.889),
        (2.32, 0.726),
    ]
    sides = [
        (-2.31, 0.838),
        (-2.1, 0.875),
        (-1.56, 0.924),
        (-1.27, 0.926),
        (-0.31, 0.809),
        (0.56, 0.779),
        (1.33, 0.845),
        (1.6, 0.815),
        (2.02, 0.66),
        (2.32, 0.523),
    ]
    deck = [
        (-2.31, 0.848),
        (-2.06, 0.826),
        (-1.78, 0.79),
        (-0.85, 0.814),
        (0.68, 0.72),
        (1.1, 0.69),
        (1.82, 0.562),
        (2.32, 0.494),
    ]

    def width(y):
        return hermite(widths, y)

    def crown(y):
        return hermite(sides, y)

    def top(x, y):
        f = abs(x) / width(y)
        return (
            mix(hermite(deck, y), crown(y), limit(f**3 * 1.27))
            - 0.035 * limit((f - 0.865) / 0.135) ** 2
            + 0.009 * (1 - f * f)
        )

    def skin(y):
        return max(
            0.153,
            0.36 + sqrt(max(0, 0.389**2 - (abs(y) - 1.375) ** 2)) if abs(abs(y) - 1.375) < 0.389 else 0.153,
        )

    for sign in (-1, 1):

        def roofdeck(u, v):
            y = mix(-2.31, 2.32, v)
            x = sign * width(y) * u * 0.975
            return (x, y, top(x, y))

        b.grid(paint, 28, 110, roofdeck, flip=sign < 0)

        def flank(u, v):
            y = mix(-2.31, 2.32, u)
            waist = exp(-(((y + 0.42) / 0.52) ** 2))
            x = (
                width(y) * (0.975 + 0.032 * sin(v * pi * 1.47) - 0.048 * v**3)
                - waist * 0.097 * sin(v * pi) ** 2
            )
            z = mix(top(width(y) * 0.975, y), skin(y), v)
            return (sign * x, y, z)

        b.grid(lambda u, v: "CoatAmber" if v > 0.87 else paint, 214, 18, flank, flip=sign > 0)
        for centre in [-1.375, 1.375]:

            def lip(u, v):
                a = (0.022 + 0.956 * u) * pi
                y = centre + cos(a) * (0.394 + 0.019 * v)
                return (sign * (width(y) * 0.992 + 0.012 * v), y, 0.36 + sin(a) * (0.394 + 0.019 * v))

            b.grid(paint, 52, 2, lip)
            b.grid(
                "Shadow",
                48,
                4,
                lambda u, v: (
                    sign * (0.61 + v * 0.34),
                    centre + 0.388 * cos(pi * u),
                    0.365 + 0.389 * sin(pi * u),
                ),
            )
            for s in [-1, 1]:
                b.box("Shadow", (sign * 0.88, centre + s * 0.378, 0.249), (0.15, 0.042, 0.22))
        b.box("Carbon", (sign * 0.93, -0.005, 0.144), (0.125, 1.98, 0.053))
        b.box("CoatAmber", (sign * 0.981, 0.015, 0.171), (0.024, 1.87, 0.018))
        for y in [-0.73, 0.778]:
            b.tube("Carbon", [flank((y + 2.31) / 4.63, 0.06 + j * 0.081) for j in range(11)], 0.004)
        b.quad(
            "Carbon",
            (sign * 0.966, -0.84, 0.64),
            (sign * 0.957, -0.46, 0.55),
            (sign * 0.94, -0.78, 0.235),
            (sign * 0.99, -0.96, 0.273),
        )
        b.box("Carbon", (sign * 0.94, -0.44, 0.724), (0.025, 0.142, 0.025))
        b.rod("Carbon", (sign * 0.782, 0.46, 0.809), (sign * 1.046, 0.454, 0.9), 0.028, 0.025)
        b.ellipse(paint, (sign * 1.075, 0.438, 0.925), (0.119, 0.107, 0.056))
        b.ellipse("CoatGlass", (sign * 1.075, 0.37, 0.919), (0.112, 0.053, 0.045))
        for j in range(3):
            y = 1.06 + j * 0.083
            b.grid(
                "Carbon",
                8,
                1,
                lambda u, v: (
                    sign * (0.676 + 0.184 * u),
                    y + 0.024 * v,
                    top(0.676 + 0.184 * u, y + 0.024 * v) + 0.006,
                ),
            )
        for j in range(2):
            a = 0.018 if not j else 0.197
            w = 0.165 if not j else 0.012
            b.grid(
                "CoatStripe",
                6,
                64,
                lambda u, v: (
                    sign * (a + w * u),
                    mix(-2.31, 2.32, v),
                    top(a + w * u, mix(-2.31, 2.32, v)) + 0.003,
                ),
            )

        # Sculpted glass canopy, A and C pillars, contrasting side windows.
        def canopy(u, v):
            y = -1.713 + v * 2.96
            z = hermite(
                [
                    (-1.713, 0.79),
                    (-1.28, 0.919),
                    (-0.638, 1.156),
                    (-0.276, 1.224),
                    (0.196, 1.216),
                    (0.461, 1.148),
                    (0.89, 0.886),
                    (1.247, 0.689),
                ],
                y,
            )
            w = hermite([(-1.713, 0.594), (-1.11, 0.622), (-0.47, 0.623), (0.17, 0.608), (1.247, 0.751)], y)
            return (sign * w * u, y, z - u * u * 0.055)

        def glass(u, v):
            if u > 0.927:
                return paint
            if 0.417 < v < 0.682:
                return "CoatStripe" if u < 0.32 else paint
            if v < 0.09 or 0.37 < v < 0.405 or 0.68 < v < 0.704:
                return "Carbon"
            return "CoatGlass"

        b.grid(glass, 26, 70, canopy, flip=sign < 0)

        def pillar(u, v):
            x, y, z = canopy(1, u)
            return (
                mix(x, sign * (0.807 + 0.034 * cos(pi * u)), v) + 0.022 * sign * sin(v * pi),
                y,
                mix(z, top(0.81, y) - 0.024, v),
            )

        def seam(i, v):
            return [
                0,
                0.317 + 0.14 * v,
                0.33 + 0.14 * v,
                0.519 + 0.038 * v,
                0.541 + 0.038 * v,
                0.72 + 0.19 * v,
                0.735 + 0.19 * v,
                1,
            ][i]

        for i, k in enumerate([paint, "Carbon", "CoatGlass", "CoatStripe", "CoatGlass", "Carbon", paint]):
            b.grid(k, 16, 12, lambda t, v: pillar(mix(seam(i, v), seam(i + 1, v), t), v), flip=sign > 0)
        b.tube("Carbon", [pillar(0.32 + 0.608 * j / 32, 0.985) for j in range(33)], 0.009)
        b.tube("Carbon", [pillar(0.319 + j * 0.401 / 32, 0.012) for j in range(33)], 0.008)
        for j in range(6):
            y = -1.43 + 0.087 * j
            b.box(
                "Carbon",
                (sign * 0.267, y, canopy(0.46, (y + 1.713) / 2.96)[2] + 0.013),
                (0.48, 0.040, 0.022),
            )
        for j in range(4):
            y = -1.862 + j * 0.086
            x = 0.73
            b.box("Carbon", (sign * x, y, top(x, y) + 0.005), (0.138, 0.043, 0.016))
        for a in [-1, 1]:
            b.box("Carbon", (sign * 0.942, a * 1.879, 0.142), (0.132, 0.222, 0.048))
        b.tube("CoatAmber", [flank(0.321 + j * 0.33 / 30, 0.77) for j in range(31)], 0.009)
        b.tube("Carbon", [flank(0.321 + j * 0.33 / 30, 0.86) for j in range(31)], 0.007)
    # Fascia surfaces wrap around the car and curve away at both corners.
    for end in [-1, 1]:

        def face(u, v):
            x = u * (0.918 if end < 0 else 0.869)
            y = end * ((2.356 if end < 0 else 2.363) - 0.134 * abs(u) ** 4 + 0.031 * sin(v * pi))
            h = top(min(abs(x), 0.795), -2.31 if end < 0 else 2.32)
            return (x, y, mix(0.158, h, v))

        def fascia(u, v):
            x = abs(u * 2 - 1)
            if end < 0:
                if v > 0.892:
                    return paint
                if v > 0.574:
                    return "Carbon" if x < 0.98 else paint
                if v < 0.258:
                    return "Carbon"
                if 0.39 < v < 0.51 and x < 0.82:
                    return paint
                return "CoatAmber" if x > 0.91 or v > 0.53 else "Shadow"
            return paint if v > 0.76 or 0.56 < x < 0.69 or x > 0.94 else "Shadow"

        b.grid(fascia, 88, 28, lambda u, v: face(u * 2 - 1, v), flip=end > 0)
        b.grid(
            paint,
            60,
            3,
            lambda u, v: mix(
                V(face(u * 2 - 1, 1)),
                V(
                    (
                        (u * 2 - 1) * (0.82 if end < 0 else 0.708),
                        end * (2.309 if end < 0 else 2.319),
                        top(
                            (u * 2 - 1) * (0.82 if end < 0 else 0.708), end * (2.309 if end < 0 else 2.319)
                        ),
                    )
                ),
                v,
            ),
        )
        for s in [-1, 1]:
            b.grid(
                paint,
                13,
                18,
                lambda u, v: mix(V(face(s, v)), V(flank(0.034 if end < 0 else 0.966, 1 - v)), u),
            )
    b.box("Shadow", (0, 0, 0.211), (1.64, 4.56, 0.131))
    b.box("Carbon", (0, -2.287, 0.17), (1.836, 0.218, 0.071))
    b.box("Carbon", (0, 2.278, 0.17), (1.85, 0.251, 0.05))
    # Recessed intake vanes, grille lattice and twin chevron marque.
    for j in range(7):
        z = 0.201 + j * 0.028
        b.box("Mid", (0, 2.397, z), (0.922, 0.011, 0.0055))
        for side in [-1, 1]:
            b.tube(
                "Mid",
                [
                    (side * x, 2.401 - 0.134 * (x / 0.869) ** 4, z + 0.018 * (x - 0.61))
                    for x in [0.61, 0.644, 0.68, 0.724, 0.764, 0.806]
                ],
                0.005,
            )
    for j in range(-20, 21):
        b.box("Carbon", (j * 0.022, 2.4, 0.289), (0.004, 0.013, 0.179))
    for side in [-1, 1]:
        b.tube(
            "CoatChrome",
            [(0, 2.387, 0.438), (side * 0.037, 2.384, 0.458), (side * 0.049, 2.377, 0.468)],
            0.007,
        )
        b.tube(
            "Aluminum",
            [(side * 0.46, 2.396, 0.213), (side * 0.46, 2.394, 0.371), (side * 0.435, 2.397, 0.39)],
            0.006,
        )
        b.tube(
            "Carbon",
            [(side * 0.5, 2.417, 0.19), (side * 0.69, 2.397, 0.19), (side * 0.89, 2.334, 0.206)],
            0.015,
        )
    b.tube("CoatAmber", [(-0.51, 2.412, 0.166), (0, 2.417, 0.165), (0.51, 2.412, 0.166)], 0.008)

    b.box("Carbon", (0, -2.393, 0.453), (0.536, 0.022, 0.148))
    b.box("Plate", (0, -2.407, 0.453), (0.497, 0.011, 0.117))
    b.box("Bay", (-0.225, -2.414, 0.453), (0.04, 0.002, 0.114))
    b.text("Shadow", "VELA  07", (0.011, -2.416, 0.454), 0.091)
    b.text("Plate", "V E N T O", (0, -2.398, 0.671), 0.053)
    b.text("Aluminum", "GT", (0.773, -2.334, 0.524), 0.042)
    for x in [-0.59, -0.4, -0.236, 0, 0.236, 0.4, 0.59]:
        b.box("Carbon", (x, -2.294, 0.186), (0.021, 0.259, 0.186))
        b.box("Mid", (x, -2.426, 0.176), (0.021, 0.014, 0.154))
    for s in [-1, 1]:
        for y, z in [(2.227, 0.52), (2.182, 0.55)]:
            pts = [(s * (0.46 + j * 0.039), y - 0.009 * j, z + j * 0.009) for j in range(11)]
            b.tube("Carbon", pts, 0.031)
            b.tube("Lamp", [(x, y + 0.024, z) for x, y, z in pts], 0.013)
        for a in range(18):
            x = s * (0.295 + a * 0.027)
            y = -2.396 + 0.134 * (x / 0.918) ** 4
            b.box("Mid", (x, y, 0.402), (0.005, 0.009, 0.118))
        for x in [0.681, 0.808]:
            y = -2.405 + 0.124 * (x / 0.94) ** 4
            b.rod("Mid", (s * x, y + 0.18, 0.301), (s * x, y, 0.301), 0.064, 0.064, 32)
            b.rod("Aluminum", (s * x, y + 0.028, 0.301), (s * x, y - 0.007, 0.301), 0.065, 0.063, 32)
            b.rod("Shadow", (s * x, y - 0.007, 0.301), (s * x, y - 0.01, 0.301), 0.052, 0.052, 32)

        def tail(x, z):
            return (s * x, -2.393 + 0.134 * (x / 0.918) ** 4, z + 0.015 * (x / 0.91) ** 2)

        for j in range(2):
            path = [
                tail(0.226 + 0.64 * i / 20, 0.716 - 0.054 * j + 0.026 * sin(pi * i / 20)) for i in range(21)
            ]
            b.tube("Shadow", path, 0.028)
            b.tube("RedLED", [(x, y - 0.016, z) for x, y, z in path], 0.014)
            b.tube("Red", [(x, y - 0.025, z + 0.002) for x, y, z in path], 0.006)
        b.tube("RedLED", [tail(0.865, 0.715), tail(0.872, 0.676), tail(0.821, 0.667)], 0.014)
        for i in range(9):
            x = 0.586 + i * 0.027
            b.tube("Red", [tail(x, 0.693), tail(x + 0.018, 0.72)], 0.004)
        # rear spoiler on swan-neck mounts
        b.rod("Carbon", (s * 0.58, -2.024, 0.81), (s * 0.58, -2.17, 0.992), 0.037, 0.022, 8)
        b.box("Carbon", (s * 0.966, -2.193, 1.005), (0.024, 0.249, 0.117))
        b.box("CoatAmber", (s * 0.982, -2.205, 1.018), (0.014, 0.18, 0.026))
    b.grid(
        "Carbon",
        44,
        8,
        lambda u, v: (
            (u * 2 - 1) * 0.972,
            -2.33 + 0.246 * v + 0.039 * (2 * u - 1) ** 2,
            0.968 + 0.041 * (v - 1) ** 2 + 0.027 * (u * 2 - 1) ** 2,
        ),
    )
    b.tube(
        "Carbon",
        [(x, -2.33 + 0.039 * x * x, 1.008 + 0.027 * x * x) for x in [-0.97, -0.48, 0, 0.48, 0.97]],
        0.013,
    )
    b.box("RedLED", (0, -2.343, 1.006), (0.35, 0.012, 0.014))
    b.finish()
    b = Builder("Stop")
    for s in [-1, 1]:
        for z in [0.718, 0.664]:
            b.tube(
                "RedLED",
                [
                    (
                        s * x,
                        -2.422 + 0.134 * (x / 0.918) ** 4,
                        z + 0.015 * (x / 0.91) ** 2 + 0.026 * sin(pi * i / 20),
                    )
                    for i, x in enumerate([0.226 + 0.64 * i / 20 for i in range(21)])
                ],
                0.021,
            )
    b.box("RedLED", (0, -2.346, 1.007), (0.52, 0.013, 0.026))
    b.finish()
    b = Builder("Wheel")

    def revolved(k, profile, n=56):
        for (x, r), (x1, r1) in zip(profile, profile[1:]):
            b.grid(
                k,
                n,
                1,
                lambda u, t: (mix(x, x1, t), mix(r, r1, t) * cos(u * tau), mix(r, r1, t) * sin(u * tau)),
            )

    revolved(
        "Tire",
        [
            (-0.139, 0.233),
            (-0.155, 0.295),
            (-0.146, 0.337),
            (-0.117, 0.356),
            (0.107, 0.356),
            (0.138, 0.351),
            (0.154, 0.323),
            (0.154, 0.289),
            (0.143, 0.261),
            (0.133, 0.249),
        ],
    )
    for x in [-0.082, -0.024, 0.024, 0.082]:
        revolved("Shadow", [(x - 0.006, 0.3565), (x + 0.006, 0.3565)])
    for i in range(44):
        a = i * tau / 44
        d = V((0, cos(a), sin(a)))
        b.box("Shadow", d * 0.356, (0.246, 0.007, 0.002), X, d.cross(X), d)
    revolved("Aluminum", [(0.138, 0.27), (0.15, 0.265), (0.15, 0.254), (0.137, 0.251)])
    revolved("Carbon", [(0.137, 0.25), (0.02, 0.25)])
    b.rod("Ceramic", (-0.083, 0, 0), (0.063, 0, 0), 0.225, 0.225, 48)
    for i in range(28):
        for rr in [0.171, 0.207]:
            a = tau * i / 28 + rr * 4
            b.rod(
                "Shadow",
                (0.063, rr * cos(a), rr * sin(a)),
                (0.066, rr * cos(a), rr * sin(a)),
                0.006,
                None,
                6,
            )
    b.box("Gold", (0.082, 0.18, 0), (0.06, 0.086, 0.179))
    for i in range(5):
        a = tau * i / 5
        for t in [-1, 1]:
            d = a + 0.19 * t
            p = V((0.117, 0.056 * cos(a), 0.056 * sin(a)))
            q = V((0.14, 0.252 * cos(d), 0.252 * sin(d)))
            b.rod("Mid", p, q, 0.032, 0.016, 7)
            b.rod("Aluminum", p + X * 0.026, q + X * 0.014, 0.008, 0.005, 6)
        b.rod(
            "Aluminum",
            (0.147, 0.042 * cos(a), 0.042 * sin(a)),
            (0.157, 0.042 * cos(a), 0.042 * sin(a)),
            0.008,
            None,
            6,
        )
    b.rod("Carbon", (0.066, 0, 0), (0.145, 0, 0), 0.07, None, 26)
    b.rod("Gold", (0.142, 0, 0), (0.16, 0, 0), 0.024, None, 22)
    b.finish()


# Closed road sampled by arc length, plus the same XYZ knots for C++ race physics.
keys = [
    (-196, 0, 13),
    (-196, 111, 14),
    (-181, 201, 19),
    (-119, 266, 28),
    (-18, 274, 32),
    (45, 205, 34),
    (130, 212, 29),
    (219, 241, 23),
    (280, 176, 17),
    (261, 93, 13),
    (178, 43, 20),
    (142, -62, 26),
    (218, -136, 31),
    (198, -218, 30),
    (97, -238, 24),
    (10, -191, 21),
    (-62, -239, 18),
    (-142, -241, 16),
    (-195, -177, 15),
    (-196, -83, 13),
]


def sample(k, t):
    p, a, b, q = [V(keys[i % len(keys)]) for i in range(k - 1, k + 3)]
    return a + (b - a) * t * t * (3 - 2 * t) + 0.5 * t * (1 - t) * ((b - p) * (1 - t) - (q - a) * t)


raw = [sample(i, j / 90) for i in range(len(keys)) for j in range(90)]
dist = [0]
for i, p in enumerate(raw):
    dist.append(dist[-1] + (raw[(i + 1) % len(raw)] - p).to_2d().length)
length = dist[-1]
N = round(length / 3)


def cp(s):
    import bisect

    s %= length
    i = bisect.bisect_right(dist, s) - 1
    return mix(raw[i], raw[(i + 1) % len(raw)], (s - dist[i]) / (dist[i + 1] - dist[i]))


def basis(s):
    p = cp(s)
    f = unit(cp(s + 1) - cp(s - 1))
    right = unit(f.cross(Z))
    return p, right, f


def at(s, x=0, z=0):
    p, r, f = basis(s)
    return p + r * x + Z * z


def tilt(s):
    return basis(s)[1].dot(basis(s + 10)[2] - basis(s - 10)[2]) / 20


def band(b, k, d1, d2, x, x2, z=0, z2=None):
    r = z2 if z2 is not None else z
    b.quad(k, at(d1, x, z), at(d1, x2, r), at(d2, x2, r), at(d2, x, z))


def prop(b, k, s, x, h, d):
    p, r, f = basis(s)
    b.box(k, p + r * x + Z * h, d, r, f)


def inscription(b, k, t, s, x, z, h):
    p, r, f = basis(s)
    b.text(k, t, p + r * x + Z * z, h, atan2(r.y, r.x))


def cabin():
    # Local axes +Y along the bonnet, Z vertical. Components have separate pivots.
    b = Builder("Cabin")
    cx = -0.283

    def arc(k, center, rx, rz, r, lo=0, hi=tau, n=48):
        x, y, z = center
        b.tube(
            k,
            [
                (x + rx * sin(lo + (hi - lo) * j / n), y, z + rz * cos(lo + (hi - lo) * j / n))
                for j in range(n + 1)
            ],
            r,
            7,
        )

    b.grid(
        "Nappa",
        74,
        15,
        lambda u, v: (
            (u - 0.5) * 1.82,
            0.36 + 0.77 * v,
            0.827 + 0.06 * sin(v * pi) + 0.032 * sin(3 * u * pi) - 0.16 * v + 0.025 * cos(7 * u * pi),
        ),
    )
    b.grid(
        "Nappa",
        70,
        14,
        lambda u, v: (
            (u - 0.5) * 1.82,
            0.371 - 0.045 * sin(v * pi),
            0.823 - 0.43 * v + 0.02 * cos(u * 7 * pi),
        ),
    )
    b.box("Carbon", (0, 0.71, 0.43), (1.79, 0.73, 0.53))
    b.box("Nappa", (0, -0.12, 0.316), (0.245, 1.27, 0.365))
    b.box("Mid", (0, -0.084, 0.51), (0.185, 0.46, 0.016))
    b.rod("Carbon", (0, 0.025, 0.51), (0, 0.025, 0.647), 0.033, 0.018, 12)
    b.ellipse("Nappa", (0, 0.025, 0.655), (0.041, 0.035, 0.032))
    for s in (-1, 1):
        # Pillars, door trims and bucket seats, bolsters and seams.
        b.box("Nappa", (0.846 * s, -0.02, 0.49), (0.124, 1.78, 0.604))
        b.tube(
            "Carbon",
            [
                (s * 0.707, 0.85, 0.75),
                (s * 0.675, 0.62, 0.953),
                (s * 0.581, 0.162, 1.243),
                (s * 0.586, -0.65, 1.203),
            ],
            0.041,
            12,
        )
        b.tube(
            "CoatAmber",
            [(s * 0.756, 0.882, 0.768), (s * 0.71, 0.635, 0.981), (s * 0.615, 0.164, 1.26)],
            0.014,
            9,
        )
        b.rod("Carbon", (s * 0.701, 0.72, 0.81), (s * 0.95, 0.59, 0.882), 0.026, 0.019)
        b.ellipse("CoatAmber", (s * 0.977, 0.6, 0.88), (0.134, 0.067, 0.069))
        b.ellipse("CoatChrome", (s * 0.977, 0.557, 0.88), (0.12, 0.036, 0.055))
        b.box("Mid", (s * 0.776, -0.073, 0.682), (0.017, 0.26, 0.037))
        b.box("CoatAmber", (s * 0.783, 0.04, 0.733), (0.009, 1.11, 0.009))
        x = s * 0.354
        b.ellipse("Nappa", (x, -0.35, 0.349), (0.253, 0.375, 0.089))
        b.ellipse("Nappa", (x, -0.595, 0.727), (0.225, 0.113, 0.352))
        b.ellipse("Carbon", (x, -0.655, 1.065), (0.127, 0.084, 0.113))
        for q in (-1, 1):
            b.ellipse("Carbon", (x + q * 0.201, -0.567, 0.716), (0.072, 0.146, 0.312))
            b.tube(
                "Stitch",
                [
                    (x + q * 0.172, -0.447, 0.528),
                    (x + q * 0.18, -0.466, 0.836),
                    (x + q * 0.126, -0.514, 0.973),
                ],
                0.003,
            )
        for j in range(8):
            b.box("Mid", (x, -0.475, 0.545 + j * 0.048), (0.269, 0.009, 0.008))
        b.rod("Nappa", (s * 0.53, -0.612, 1.152), (s * 0.338, -0.357, 0.36), 0.031, 0.02)
    b.box("Nappa", (0, -0.135, 1.286), (1.18, 0.964, 0.064))
    b.box("Carbon", (0, 0.37, 0.758), (1.54, 0.034, 0.112))
    b.box("Mid", (0, 0.351, 0.81), (1.54, 0.01, 0.006))
    b.box("CoatAmber", (0, 0.346, 0.709), (1.52, 0.01, 0.004))
    for x in [-0.628, 0.046, 0.212, 0.603]:
        b.box("Shadow", (x, 0.345, 0.764), (0.149, 0.016, 0.069))
        for j in range(5):
            b.box("Mid", (x, 0.332, 0.74 + j * 0.012), (0.146, 0.012, 0.004))
        b.box("Aluminum", (x, 0.326, 0.759), (0.025, 0.006, 0.009))
    # Twin instrument bezels, illuminated scale marks, real moving pointers.
    b.ellipse("Nappa", (cx, 0.587, 0.875), (0.256, 0.173, 0.115), 36, 18)
    b.box("Carbon", (cx, 0.442, 0.871), (0.347, 0.08, 0.125))
    for index, x in enumerate([cx - 0.08, cx + 0.08]):
        b.rod("Shadow", (x, 0.386, 0.879), (x, 0.471, 0.879), 0.079, 0.079, 42)
        arc("Mid", (x, 0.383, 0.879), 0.078, 0.078, 0.004)
        arc("Cool", (x, 0.381, 0.879), 0.074, 0.074, 0.00092, -2.36, 2.36)
        for j in range(41):
            angle = -2.356 + 4.712 * j / 40
            u = V((sin(angle), 0, cos(angle)))
            p = V((x, 0.38, 0.879))
            b.rod(
                "Lamp" if j < 33 else "RedLED",
                p + u * (0.06 if j % 5 == 0 else 0.065),
                p + u * 0.071,
                0.0012,
                None,
                5,
            )
            if j % 5 == 0:
                b.text("Plate", str(j // 5 if not index else j * 7), p + u * 0.048, 0.011)
        b.text("Cool", "RPM" if not index else "KM/H", (x, 0.381, 0.849), 0.009)
    b.box("Carbon", (0.076, 0.317, 0.659), (0.223, 0.027, 0.109))
    b.box("Shadow", (0.076, 0.299, 0.659), (0.213, 0.006, 0.098))
    b.text("Cool", "N A R A E", (0.076, 0.293, 0.664), 0.024)
    b.text("Lamp", "H O R I Z O N", (0.076, 0.293, 0.633), 0.0095)
    for j in range(4):
        x = 0.222 + j * 0.051
        b.rod("Carbon", (x, 0.322, 0.653), (x, 0.366, 0.653), 0.021, None, 16)
        arc("Aluminum", (x, 0.321, 0.653), 0.019, 0.019, 0.0015, n=16)
    # Near field body panels with twin raised fenders.
    b.grid(
        "CoatSolar",
        58,
        25,
        lambda u, v: (
            (u - 0.5) * 1.852,
            1.032 + 1.23 * v,
            0.719 - 0.168 * v + 0.038 * cos(u * 2 * pi) + 0.061 * abs(2 * u - 1) ** 4,
        ),
    )
    for s in [-1, 1]:
        b.tube(
            "Carbon", [(s * 0.32, 1.045, 0.742), (s * 0.56, 1.56, 0.674), (s * 0.732, 2.115, 0.627)], 0.012
        )
    b.finish()
    b = Builder("Steering")
    arc("Nappa", (0, 0, 0), 0.18, 0.167, 0.0195, n=72)
    arc("CoatAmber", (0, 0, 0), 0.18, 0.167, 0.0204, -0.043, 0.043, 4)
    for s in [-1, 1]:
        arc("Carbon", (0, 0, 0), 0.177, 0.168, 0.022, s * 0.96, s * 2.12, 20)
        arc("Stitch", (0, -0.014, 0), 0.165, 0.154, 0.00158, s * 0.971, s * 2.10, 17)
        b.tube("Carbon", [(s * 0.17, 0.003, -0.021), (s * 0.092, -0.004, -0.012), (0, 0, 0)], 0.021, 9)
        b.tube(
            "Mid",
            [(s * 0.144, -0.016, -0.038), (s * 0.067, -0.021, -0.045), (s * 0.027, -0.014, -0.135)],
            0.005,
        )
        b.box("Shadow", (s * 0.107, -0.022, -0.01), (0.071, 0.01, 0.049))
        for j in range(3):
            b.box("Aluminum", (s * (0.089 + 0.014 * j), -0.029, 0.002), (0.006, 0.002, 0.005))
        b.box("Red", (s * 0.105, -0.029, -0.017), (0.02, 0.003, 0.005))
        b.box("Mid", (s * 0.142, 0.052, 0.056), (0.024, 0.019, 0.115))
    b.box("Carbon", (0, 0, -0.116), (0.047, 0.02, 0.092))
    b.rod("Nappa", (0, -0.029, 0), (0, 0.046, 0), 0.074, 0.069, 40)
    arc("Mid", (0, -0.031, 0), 0.068, 0.068, 0.0014)
    b.tube("Aluminum", [(-0.027, -0.031, 0.014), (0, -0.031, -0.009), (0.027, -0.031, 0.014)], 0.003)
    b.text("Plate", "GT", (0, -0.034, -0.029), 0.014)
    b.finish()
    b = Builder("Needle")
    b.box("RedLED", (0, 0, 0.024), (0.003, 0.002, 0.079))
    b.rod("Mid", (0, -0.002, 0), (0, 0.003, 0), 0.0075, None, 12)
    b.finish()
    b = Builder("Phantom")

    def shell(u, v):
        y = v * 4.68 - 2.34
        w = 0.903 + 0.083 * cos(y * 3.97) - 0.059 * (abs(y) / 2.34) ** 5
        a = tau * u
        h = 0.59 + 0.422 * exp(-(((y + 0.105) / 1.21) ** 4))
        return (
            w * math.copysign(abs(sin(a)) ** 0.59, sin(a)) * (1 - 0.213 * max(0, cos(a))),
            y,
            0.166 + h * (0.5 + 0.5 * math.copysign(abs(cos(a)) ** 0.47, cos(a))),
        )

    b.grid("Ghost", 28, 49, shell)
    for s in [-1, 1]:
        b.box("GhostEdge", (s * 0.568, -2.35, 0.59), (0.616, 0.021, 0.045))
        for p in [-1.375, 1.375]:
            b.rod("Ghost", (0.712 * s, p, 0.35), (0.974 * s, p, 0.35), 0.353, None, 26)
        b.box("Ghost", (s * 0.576, -2.077, 0.855), (0.022, 0.166, 0.311))
    b.box("GhostEdge", (0, -2.14, 1.01), (1.923, 0.211, 0.027))
    b.box("Ghost", (0, -2.31, 0.43), (1.67, 0.023, 0.491))
    b.finish()


def circuit():
    road = Builder("Course")
    road.grid(
        "Asphalt",
        8,
        N,
        lambda u, v: at(v * length, (u - 0.5) * 15.5),
        True,
        lambda u, v: (u, v * length / 16),
    )
    for j in range(N):
        s = j * length / N
        t = (j + 1) * length / N
        bend = tilt(s)
        for sign in [-1, 1]:
            band(road, "Paint", s, t, sign * 7.01, sign * 7.18, 0.018)
            band(road, "Stone", s, t, sign * 7.7, sign * 10.04, -0.033, -0.05)
            if abs(bend) > 0.0045:
                first = 7.22 * sign
                last = 8.21 * sign
                k = "Signal" if j % 2 else "Paint"
                band(road, k, s, t, first, last, 0.023, 0.076)
                band(road, "Jade", s, t, last, 9.38 * sign, 0.055, 0.018)
            if j % 4 == 0:
                band(road, "Paint", s, t, sign * 3.67, sign * 3.77, 0.015)
        if j % 6 == 0:
            band(road, "Paint", s, t, -0.066, 0.066, 0.015)
    for x in range(36):
        for j in range(3):
            band(
                road,
                "Paint" if (x + j) % 2 else "Shadow",
                j * 0.401,
                (j + 1) * 0.401,
                -7.2 + x * 0.4,
                -6.8 + x * 0.4,
                0.038,
            )
    for i in range(16):
        s = -5 - i * 6
        x = (-1 if i % 2 else 1) * 2.37
        band(road, "Paint", s - 0.134, s, x - 1.37, x + 1.37, 0.022)
        for dx in [-1.37, 1.27]:
            band(road, "Paint", s - 0.91, s, x + dx, x + dx + 0.1, 0.02)
    road.finish()
    b = Builder("Rail")
    for j in range(N):
        s = j * length / N
        t = (j + 1) * length / N
        for sign in [-1, 1]:
            if -112 < s - length < 0 or s < 64:
                band(
                    b,
                    "Banner" if j % 6 in [1, 2, 3] else "Jade",
                    s,
                    t,
                    sign * 9.84,
                    sign * 9.84,
                    -0.09,
                    1.26,
                )
                band(b, "Paint", s, t, sign * 9.84, sign * 10.1, 1.26, 1.26)
                band(b, "Lime", s, t, sign * 9.826, sign * 9.826, 0.11, 0.186)
                if j % 2 == 0:
                    prop(b, "Barrier", s, sign * 9.99, 2.7, (0.06, 0.07, 3.1))
                for z in [2.49, 3.24, 4.19]:
                    band(b, "Mid", s, t, sign * 9.975, sign * 9.975, z, z + 0.023)
            else:
                x = sign * 9.92
                for z, w in [(0.41, 0.25), (0.785, 0.21)]:
                    band(b, "Barrier", s, t, x, x, z - w * 0.5, z + w * 0.5)
                    band(b, "Shadow", s, t, x - sign * 0.005, x - sign * 0.005, z - 0.034, z + 0.017)
                    band(b, "Plate", s, t, x, x + sign * 0.105, z + w * 0.5, z + w * 0.5)
                if j % 2 == 0:
                    prop(b, "Mid", s, sign * 10.015, 0.44, (0.15, 0.119, 1.12))
                    prop(b, "Paint", s, sign * 9.893, 0.842, (0.085, 0.155, 0.116))
    b.finish()
    b = Builder("Paddock")
    for i in range(12):
        s = -97 + i * 11.63
        prop(b, "Chalk", s, 16, 3.1, (10.43, 11.57, 6.36))
        for z in [3.48, 6.28]:
            prop(b, "Stone", s, 15, z, (11.15, 11.57, 0.28))
        prop(b, "Bay", s, 10.57, 4.82, (0.29, 11.24, 2.48))
        prop(b, "Banner", s, 10.59, 1.61, (0.24, 10.52, 3.14))
        for j in range(4):
            prop(b, "Barrier", s + j * 2.84 - 4.1, 10.35, 4.82, (0.245, 0.18, 2.72))
        for j in range(6):
            prop(b, "Mid", s, 10.375, 0.25 + j * 0.51, (0.18, 10.44, 0.111))
        prop(b, "Jade", s, 10.28, 3.38, (0.195, 11.57, 0.38))
        prop(b, "Lamp", s, 10.26, 6.21, (0.117, 9.3, 0.094))
        if i in (3, 9):
            prop(b, "Bay", s, 17, 8.3, (9, 11, 4))
            prop(b, "Chalk", s, 17, 10.4, (11, 12, 0.57))
    for m, title in [(2.2, "M A R E A"), (length * 0.333, "COSTA    VELA"), (length * 0.666, "V E N T O")]:
        for sign in [-1, 1]:
            prop(b, "Banner", m, 10.09 * sign, 3.67, (0.67, 0.85, 7.27))
            prop(b, "Jade", m - 0.46, 10.09 * sign, 3.2, (0.43, 0.11, 5.8))
            prop(b, "Signal", m, sign * 10.1, 1, (0.98, 1.39, 1.99))
        prop(b, "Banner", m, 0, 6.78, (21, 0.93, 2.27))
        prop(b, "Jade", m - 0.473, 0, 5.692, (21, 0.045, 0.105))
        for x in [-6.41, 6.41]:
            for j in range(3):
                x0 = x + j * 0.625 - 0.625
                b.quad(
                    "Lime" if j < 2 else "Jade",
                    at(m - 0.49, x0 - 0.44, 6.09),
                    at(m - 0.49, x0, 6.09),
                    at(m - 0.49, x0 + 0.69, 7.458),
                    at(m - 0.49, x0 + 0.25, 7.458),
                )
        inscription(b, "Plate", title, m - 0.51, 0, 6.814, 1.23)
        if m < 5:
            for j in range(-2, 3):
                x = j * 0.62
                prop(b, "Carbon", m, x, 5.31, (0.58, 0.46, 0.7))
                b.rod("Cool", at(m - 0.27, x, 5.28), at(m - 0.23, x, 5.28), 0.178, None, 12)
    for s in [-101 + i * 9 for i in range(19)] + [137, 263, 500, 698, 871, 1005, 1260, 1431, 1530]:
        for sign in [-1, 1]:
            x = sign * 10.38
            b.rod("Aluminum", at(s, x, 0), at(s, x, 6.46), 0.034, None, 6)
            k = "Jade" if int(s) % 3 else "Lime"
            b.grid(
                k,
                4,
                3,
                lambda u, v: at(
                    s + u * 0.71,
                    x + sin(u * 4) * 0.14 + u * sign * 0.88,
                    3.12 + v * (3.38 - 0.39 * u) + 0.36 * u,
                ),
            )
            b.tube("Banner", [at(s, x, 6.48), at(s + 0.71, x + 0.88 * sign, 6.34)], 0.025)
    for s in range(45, int(length), 67):
        for sign in [-1, 1]:
            if sign == 1 and s > length - 111:
                continue
            b.rod("Mid", at(s, sign * 10.85, 0), at(s, sign * 10.85, 7), 0.09, 0.058, 7)
            b.rod("Mid", at(s, sign * 10.85, 7), at(s, sign * 8.4, 7.46), 0.058, 0.041, 7)
            prop(b, "Carbon", s, sign * 8.24, 7.48, (0.88, 0.26, 0.13))
            prop(b, "Lamp", s, sign * 8.24, 7.405, (0.83, 0.215, 0.035))
    # Direction boards on the outside of each turn.
    for s in range(0, int(length), 14):
        k = tilt(s)
        if abs(k) < 0.0103:
            continue
        sign = 1 if k > 0 else -1
        x = -sign * 10.75
        prop(b, "Banner", s, x, 1.68, (1.61, 0.15, 1.48))
        for a in [-1, 1]:
            b.quad(
                "Lime",
                at(s - 0.084, x + 0.575 * sign, 1.68),
                at(s - 0.084, x + 0.005 * sign, 1.68),
                at(s - 0.084, x - 0.594 * sign, 1.68 + a * 0.56),
                at(s - 0.084, x - 0.024 * sign, 1.68 + a * 0.56),
            )
        prop(b, "Mid", s, x, 0.48, (0.13, 0.14, 0.99))
    for origin in [157, 491, 803, 1133, 1440]:
        for distance in [50, 100]:
            s = origin - distance
            x = -10.37 if tilt(origin) > 0 else 10.37
            prop(b, "Plate", s, x, 1.721, (1.6, 0.19, 1.21))
            prop(b, "Mid", s, x, 0.62, (0.13, 0.12, 1.24))
            inscription(b, "Shadow", str(distance), s - 0.107, x, 1.74, 0.566)
    b.finish()
    b = Builder("ContactPatch")
    b.grid("Contact", 8, 8, lambda u, v: ((u - 0.5) * 2.27, (v - 0.5) * 4.92, 0.004))
    b.finish()


props = {}


def place(name, key, pos, scale=(1, 1, 1), angle=0, shadow=True, far=670):
    props[name] = dict(
        kind="model", asset=key, at=world(pos), scale=list(scale), rot=[0, angle, 0], shadow=shadow, far=far
    )


def island():
    b = Builder("Verge")
    for sign in [-1, 1]:
        for j in range(N):
            s = j * length / N
            t = (j + 1) * length / N

            def shore(d, idx):
                x = [9.8, 13, 18, 25, 34, 58][idx]
                inland = sign > 0
                h = (
                    [-0.049, 0.1, 0.26, 0.75, 1.8, -7.8] if inland else [-0.049, 0.08, -0.16, -3, -18, -55]
                )[idx]
                z = h + (
                    0.0
                    if idx < 2
                    else (sin(d * 0.066) * 1.52 + sin(d * 0.221) * 0.74 + sin(d * 0.012 - 1) * 2.1)
                    * idx
                    * 0.337
                )
                return at(d, sign * x, z)

            for i in range(5):
                k = (
                    ("Grass" if sign > 0 else "Ground")
                    if i < 2
                    else ("Grass" if sign > 0 and i < 4 else "Cliff")
                )
                b.quad(k, shore(s, i), shore(t, i), shore(t, i + 1), shore(s, i + 1))
    b.finish()
    # Stepped ridges and offshore islets.
    b = Builder("Island")

    def mountain(x, y, h, a, w, k, n, phase):
        def peak(u, v):
            t = u * tau
            noise = sin(7 * t + phase) * 0.12 + sin(t * 17 + 2 * v) * 0.069 + sin(t * 3 + phase) * 0.13
            r = 0.022 + v * (1 + 0.25 * sin(3 * t) + noise)
            z = (
                h * (1 - v**1.59)
                + 0.061 * h * sin(8 * t + phase + v * 8) * sin(v * pi) ** 0.6
                + v * (1 - v) * noise * 1.41 * h
                + sin(4 * v + phase) * h * 0.065
                - h * 0.25 * v
                - 9 * v
                - 0.23 * h * abs(sin(t * 7 + phase + 4 * v) * sin(pi * v))
            )
            return (x + a * (r * cos(t) + 0.14 * v), y + w * r * sin(t), z)

        b.grid(k, n + 14, 18, peak, True)

    mountain(20, -7, 9, 246, 290, "Ground", 42, 2)
    for i in range(24):
        x, y = rng.uniform(-89, 76), rng.uniform(-128, 133)
        mountain(
            x,
            y,
            rng.uniform(37, 62),
            rng.uniform(34, 76),
            rng.uniform(30, 65),
            "Hills" if i % 3 else "Cliff",
            22,
            i,
        )

    # Continuous eroded ridgelines, with secondary foothills and a low pass facing the sea.
    def ridge(u, v):
        a = tau * u
        centre = 640 + 55 * sin(a * 5) + 31 * sin(7 * a)
        r = centre + v * 234 - 223
        p = r * cos(a)
        q = r * sin(a)
        rough = sum(
            abs(sin(p * fr + q * fr * 0.41) * cos(q * fr - 0.21 * p * fr)) * amp
            for fr, amp in [(0.022, 47), (0.052, 27), (0.095, 17), (0.184, 12), (0.37, 6), (0.67, 3)]
        )
        profile = 0.66 + 0.21 * sin(a * 7) + 0.13 * cos(13 * a) - 0.08 * sin(a * 26) + 0.04 * cos(a * 53)
        valley = 0.23 + 0.77 * limit((cos(a) + 0.93) * 4)
        swell = sin(v * pi) ** 1.13
        z = -24 + valley * swell * (profile * 92 + rough * 0.67 - 34 + 8 * sin(a * 38 + v * 4))
        z += swell * (5.3 * sin(p * 0.083) * cos(q * 0.092) + 2.5 * sin(p * 0.28 + q * 0.16))
        return (p + 30, q, z)

    b.grid(lambda u, v: "Ridge" if v > 0.215 else "Hills", 688, 37, ridge, True)
    for x, y, h in [
        (-389, 198, 74),
        (-370, 122, 34),
        (-429, 248, 55),
        (-426, -172, 64),
        (-470, -200, 43),
        (-243, 326, 84),
        (-354, 408, 153),
        (-541, 527, 223),
        (-410, 560, 177),
    ]:
        mountain(x, y, h * 0.43, h * 1.19, h * 0.89, "Cliff" if h < 76 else "Hills", 67, y)
    b.finish()
    for kind in ["PineTree", "CypressTree", "Palm", "Stonecrop", "Bush"]:
        b = Builder(kind)

        def tuft(p, r, h, k, n=8):
            def silhouette(u, v):
                a = u * tau
                s = (0.86 + 0.16 * sin(a * 3 + v * 14) + 0.14 * cos(a * 5 + v * 8)) * (sin(v * pi) ** 0.51)
                return V(p) + V(
                    (r * s * cos(a), r * s * sin(a), h * (v - 0.22 + 0.096 * sin(3 * a + v * 9)))
                )

            b.grid(k, n, 4, silhouette, True)
            # Leaf sprays cut the canopy silhouette into smaller irregular clusters.
            for j in range(16):
                u = (j * 0.618034) % 1
                v = 0.14 + 0.767 * ((j * 0.42849) % 1)
                d = V((cos(tau * u), sin(tau * u), 0.7 * (v - 0.5)))
                across = V((-d.y, d.x, 0))
                a = silhouette(u, v)
                tip = a + d * 0.315 * r + Z * 0.152 * h
                b.quad(
                    "Leaf" if j % 7 == 0 else k,
                    a - Z * 0.078 * h,
                    a - across * 0.16 * r,
                    tip,
                    a + across * 0.18 * r,
                )
                b.quad(k, a - d * 0.12 * r, a - Z * 0.131 * h, tip, a + Z * 0.155 * h)

        if kind == "CypressTree":
            b.rod("Bark", (0, 0, -0.8), (0, 0, 7), 0.194, 0.079, 7)
            for j in range(11):
                tuft(
                    (0.084 * sin(j), 0.1 * cos(j), 1 + j * 0.664),
                    0.937 * (1 - (j / 11) ** 3),
                    2.74 - j * 0.14,
                    ["Cypress", "Pine", "Cypress"][j % 3],
                    7,
                )
        if kind == "PineTree":
            b.rod("Bark", (0, 0, -1), (0, 0, 5.8), 0.265, 0.13, 7)
            for j in range(12):
                a = j * 2.392
                p = (sin(a) * 1.79, cos(a) * 1.79, 4.55 + j * 0.142)
                b.rod("Bark", (0, 0, 2.84 + j * 0.128), p, 0.099, 0.03, 5, False)
                tuft(p, 1.65, 1.39, rng.choice(["Pine", "Leaf", "Cypress"]), 7)
            tuft((0, 0, 5.61), 2.17, 1.46, "Pine", 9)
        if kind == "Bush":
            for j in range(7):
                tuft(
                    (sin(j * 4), cos(j * 4), -0.42),
                    0.83,
                    1 + rng.random() * 0.92,
                    rng.choice(["Pine", "Grass", "Leaf"]),
                    6,
                )
        if kind == "Stonecrop":
            rocks = [(0, 0, 0, 1), (0.68, 0.19, -0.2, 0.61), (-0.42, -0.57, -0.28, 0.65)]
            for x, y, z, r in rocks:
                b.grid(
                    "Cliff",
                    15,
                    9,
                    lambda u, v: (
                        x
                        + r
                        * cos(u * tau)
                        * (
                            0.88
                            - 0.32 * v
                            + 0.11 * sin(6 * pi * u + v * 5)
                            + 0.07 * sin(8 * pi * u + v * 12)
                        ),
                        y + r * sin(u * tau) * (0.93 - 0.49 * v + 0.09 * sin(tau * 5 * u + 7 * v)),
                        z
                        + r
                        * (
                            v * 1.54
                            - 0.83
                            + 0.123 * sin(u * 4 * pi + v * 5)
                            + 0.09 * cos(8 * pi * u + v * 8)
                        ),
                    ),
                    True,
                )
                b.ellipse("Cliff", (x, y, z + 0.41 * r), (0.63 * r, 0.49 * r, 0.36 * r), 7, 4)
        if kind == "Palm":
            for i in range(16):

                def trunk(j):
                    return V((0.38 * sin(j * 0.16), j * 0.05, j * 0.597 - 0.46))

                b.rod("Bark", trunk(i), trunk(i + 1), 0.226 - i * 0.002, 0.183 - i * 0.002, 7, False)
            p = trunk(16)
            for i in range(19):
                a = i * 2.4
                d = V((cos(a), sin(a), 0))
                right = d.cross(Z)
                f = rng.uniform(2.7, 4.4)
                rise = i * 0.205 - 1.04

                def leaf(t):
                    return p + d * t * f + Z * (rise * t + 1.34 * sin(t * pi))

                k = rng.choice(["Pine", "Cypress", "Leaf"])
                for j in range(26):
                    t = j / 26
                    w = 0.57 * (0.22 + sin(t * pi))
                    for sign in [-1, 1]:
                        tip = right * sign * w + d * 0.34 - Z * (0.31 + 0.05 * sin(i + j))
                        b.quad(
                            k,
                            leaf(t),
                            leaf(t + 0.039),
                            leaf(t + 0.016) + tip * (0.86 + 0.25 * sin(j * 3 + i)),
                            leaf(t) + tip * (0.92 + 0.25 * sin(j * 3 + i)),
                        )
        b.finish()
    for sign in [-1, 1]:
        for j in range(0, int(length), 6):
            sea = sign < 0 and (j < 260 or j > length - 245)
            if sign > 0 and (j > length - 115 or j < 53):
                continue
            if sea and j % 4 != 0:
                continue
            s = j + rng.random() * 3
            x = rng.uniform(11.8, 17)
            k = rng.choice(["CypressTree", "PineTree", "Bush", "Bush", "Stonecrop", "CypressTree"])
            if sea:
                k = "Palm"
            if sign > 0 and (58 < j < 174 or 830 < j < 1020):
                k = "Palm"
            h = rng.uniform(0.6, 1.39)
            z = -0.49
            if k == "Stonecrop":
                h = rng.uniform(2.5, 6.7)
                x = 19
                z = 0.31
            place("grove" + str(len(props)), k, at(s, sign * x, z), (h, h, h), j * 58 % 360, True, 252)
    for i in range(356):
        s = rng.uniform(0, length)
        scale = rng.uniform(0.65, 1.76)
        x = rng.uniform(16, 29)
        if s < 57 or s > length - 110:
            continue
        place(
            "hedge" + str(i),
            rng.choice(["PineTree", "Bush", "CypressTree"]),
            at(s, x, -1.23),
            (scale, scale, scale),
            i * 43 % 360,
            False,
            180,
        )
    for i in range(115):
        s = rng.random() * length
        h = rng.uniform(3.4, 8)
        place("rock" + str(i), "Stonecrop", at(s, 24, 0.23), (h, h, h * 1.48), i * 36 % 360, True, 310)
    # Bunches of bent blades and seed heads, instanced only in the near verge.
    local = random.Random(317)
    b = Builder("Tuft")
    for j in range(114):
        p = V((local.uniform(-0.92, 0.92), local.uniform(-0.51, 0.51), -0.067))
        a = j * 2.4
        s = V((cos(a), sin(a), 0))
        d = s.cross(Z)
        q = p + Z * local.uniform(0.16, 0.46) + d * 0.106
        b.quad(
            local.choice(["Grass", "Leaf", "Ground", "Pine"]),
            p + s * 0.018,
            p - s * 0.019,
            q + d * 0.037,
            q + s * 0.004,
        )
        if j % 6 == 0:
            b.rod("Dune", q, q + d * 0.046 + Z * 0.095, 0.007, 0.002, 3, False)
    b.finish()
    for i in range(670):
        dist = local.uniform(0, length)
        side = local.choice([-1, 1])
        if side == 1 and (dist < 54 or dist > length - 120):
            continue
        h = local.uniform(0.66, 1.36)
        place(
            "tuft" + str(i),
            "Tuft",
            at(dist, side * local.uniform(10.27, 12.74), 0.028),
            (h, h, h),
            i * 39 % 360,
            False,
            69,
        )
    # Harbour tower with lantern.
    b = Builder("Marina")
    for s in [99, 551, 937, 1557]:
        p = at(s, -20, -3)
        b.rod("Stone", p, p + Z * 5, 5, 3.87, 24)
        for j in range(5):
            b.rod(
                "Chalk" if j % 2 == 0 else "Signal",
                p + Z * (4 + 3 * j),
                p + Z * (7 + 3 * j),
                2.36 - j * 0.175,
                2.185 - j * 0.175,
                30,
            )
        b.rod("Banner", p + Z * 19, p + Z * 19.65, 2.306, None, 24)
        b.rod("Lamp", p + Z * 19.65, p + Z * 21.7, 1.33, None, 14)
        b.rod("Signal", p + Z * 21.7, p + Z * 22.92, 1.99, 0.1, 24)
        for j in range(12):
            q = p + V((1.39 * cos(j * pi / 6), 1.39 * sin(j * pi / 6), 0))
            b.rod("Banner", q + Z * 19.6, q + Z * 21.8, 0.088, None, 6)
    for i in range(45):
        s = rng.choice([470, 765, 1095, 1346, 1600]) + rng.uniform(-53, 57)
        p = at(s, -rng.uniform(19, 33), -7.6)
        w, h = rng.uniform(3.2, 6.5), rng.uniform(8.5, 14)
        b.box(rng.choice(["Chalk", "Chalk", "Dune"]), p + Z * h * 0.5, (w, 5, h))
        for sign in [-1, 1]:
            b.quad(
                "Roof",
                p + V((-w * 0.58, 0, h + 1.6)),
                p + V((w * 0.58, 0, h + 1.6)),
                p + V((w * 0.58, sign * 2.9, h)),
                p + V((-w * 0.58, sign * 2.9, h)),
            )
            b.quad(
                "Roof",
                p + V((sign * w * 0.499, -2.87, h)),
                p + V((sign * w * 0.499, 2.87, h)),
                p + V((sign * w * 0.499, 0.032, h + 1.56)),
                p + V((sign * w * 0.499, -0.032, h + 1.56)),
            )
            b.box("Stone", p + V((0, sign * 2.48, h - 0.094)), (w + 0.38, 0.28, 0.22))
            b.box("Chalk", p + V((w * 0.32, 1, h + 0.64)), (0.56, 0.61, 2.66))
            for j in range(3):
                b.box("Stone", p + V((sign * w * 0.508, j * 1.46 - 1.46, h - 2.44)), (0.23, 1.06, 0.126))
                b.box("Chalk", p + V((sign * w * 0.517, j * 1.46 - 1.46, h - 1.74)), (0.079, 0.058, 1.29))
                b.box("Bay", p + V((sign * w * 0.5, j * 1.46 - 1.46, h - 1.74)), (0.12, 0.86, 1.29))
                b.box("Bay", p + V((j * w * 0.31 - w * 0.31, sign * 2.5, h - 1.74)), (0.75, 0.13, 1.29))
    for i in range(21):
        p = V((rng.uniform(-352, -258), rng.uniform(-423, 362), 0.13))
        b.box("Plate", p, (2, 8, 2))
        b.rod("Carbon", p, p + Z * 15, 0.071, None, 6)
        b.quad("Sail", p + Z * 2, p + Z * 14, p + Z * 13.87 - Y * 0.23, p + Z * 3 - Y * 4.8)
        b.quad(
            "Sail" if i % 4 else "Signal",
            p + Z * 3,
            p + Z * 12,
            p + Z * 11.77 + Y * 0.11,
            p + Z * 3 + Y * 3.8,
        )
    for i, (x, y, z, r) in enumerate(
        [
            (-258, 166, 73, 1.3),
            (-299, 235, 101, 1),
            (-301, 155, 54, 0.66),
            (307, 63, 112, 1.8),
            (312, 108, 80, 1.12),
            (-111, -324, 94, 1.45),
        ]
    ):
        p = V((x, y, z))
        b.grid(
            lambda u, v: (
                ("Chalk" if int(u * 12) % 2 == 0 else ["Signal", "Jade", "Lime"][i % 3])
                if v > 0.15
                else "Banner"
            ),
            36,
            18,
            lambda u, v: (
                p
                + r
                * V(
                    (
                        cos(u * tau) * (1 + 6 * sin(pi * v) ** 0.7) * (0.58 + 0.69 * v),
                        sin(u * tau) * (1 + 6 * sin(pi * v) ** 0.7) * (0.58 + 0.69 * v),
                        17 * v - 8,
                    )
                )
            ),
        )
        b.box("Bark", p - Z * 10 * r, (1.7 * r, 1.7 * r, 1.6 * r))
        b.rod("Shadow", p - Z * 8 * r, p - Z * 10 * r, 0.19, None, 6)
    b.finish()


def write(name, obj):
    (root / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf8")


def main():
    body()
    cabin()
    circuit()
    island()
    write("art/blender.json", manifest)
    bpy.context.view_layer.objects.active = None
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.save_as_mainfile(filepath=str(art / "Marea.blend"), compress=True)
    for k in ["Course", "Rail", "Paddock", "Marina", "Island", "Verge"]:
        place(k, k, (0, 0, 0), shadow=k not in ["Course", "Island", "Verge"], far=1350)
    for name, key in [
        ("body", "Vento"),
        ("leftF", "Wheel"),
        ("rightF", "Wheel"),
        ("leftR", "Wheel"),
        ("rightR", "Wheel"),
        ("brake", "Stop"),
        ("contact", "ContactPatch"),
        ("cabin", "Cabin"),
        ("rim", "Steering"),
        ("rpmPin", "Needle"),
        ("speedPin", "Needle"),
        ("phantom", "Phantom"),
    ]:
        place(name, key, cp(0), shadow=key in ["Vento", "Wheel"])

    props["sea"] = dict(
        kind="water", at=[0, -0.25, 0], size=[2600, 1, 2600], mat="sea", resolution=64, shadow=False
    )
    params = dict(
        path=[world(cp(j * length / N)) for j in range(N)],
        halfWidth=7.6,
        laps=3,
        chassis="body",
        cockpit=["cabin", "rim", "rpmPin", "speedPin"],
        ghost="phantom",
        wheels=["leftF", "rightF", "leftR", "rightR"],
        lamps="brake",
        contact="contact",
        wheelbase=2.75,
        track=1.738,
        radius=0.356,
    )
    worldcfg = dict(
        spawn=world(cp(0)),
        far=1270,
        fov=52,
        environment="coastsky",
        ibl=2.36,
        sun=[-0.77, 0.65, -0.43],
        energy=2.85,
        sunlight="#ffe4c3",
        fill=0.64,
        ambient="#b3c5dc",
        horizon="#ffe5c7",
        zenith="#237bed",
        clouds=0.512,
        shadows=True,
        fog=0.00104,
        mist="#99b5d4",
        volume=0.00026,
        scatter=0.13,
        contrast=1.085,
        bloom=0.17,
        exposure=0.81,
        saturation=0.99,
    )

    def snd(asset, db, loop=False):
        return dict(op="sound", asset=asset, db=db, loop=loop)

    rules = {
        "power": dict(
            on="start", actions=[snd("motor", -11, True), snd("air", -23, True), snd("skid", -12, True)]
        )
    }
    for event, key, db in [
        ("nitro", "go", -8),
        ("charged", "split", -8),
        ("countdown", "count", -5),
        ("depart", "go", -6),
        ("lap", "chime", -5),
        ("complete", "end", -4),
        ("bump", "thud", -3),
        ("shift", "clutch", -10),
        ("split", "split", -9),
    ]:
        rules[event] = dict(on=event, actions=[snd(key, db)])
    files = {k: "assets/" + k + ".glb" for k in manifest}
    for k in ["motor", "air", "skid", "count", "go", "chime", "end", "thud", "clutch", "split"]:
        files[k] = "assets/" + k + ".wav"
    files["coastsky"] = "assets/coastsky.jpg"
    overrides = {}
    for key, tex, base in [
        ("Cliff", "rock_face", "e4d5bd"),
        ("Hills", "rocky_terrain_02", "849862"),
        ("Grass", "rocky_terrain_02", "a9ac62"),
        ("Ridge", "rock_face", "a1acb5"),
        ("Ground", "rocky_terrain_02", "e7ca95"),
        ("Stone", "rock_face", "c5c0b5"),
        ("Asphalt", "road_damaged_clean", "b9bec7"),
    ]:
        for suffix in ["diff", "nor_gl", "rough"]:
            files[tex + "_" + suffix] = (
                "assets/"
                + tex
                + "_"
                + suffix
                + "_1k"
                + (".png" if tex == "rocky_terrain_02" and suffix != "rough" else ".jpg")
            )
        overrides["bind_" + key] = dict(
            texture=tex + "_diff",
            normal=tex + "_nor_gl",
            orm=tex + "_rough",
            color="#" + base,
            roughness=0.84,
        )
    g = dict(
        format=1,
        title="나래 호라이즌 / Costa Vela",
        hud=dict(
            chapter="NARAE HORIZON   /   TIME ATTACK",
            objective="W   /   START",
            reticle=False,
            compass=False,
            ending="FINISH",
        ),
        world=worldcfg,
        materials=dict(
            **overrides,
            sea=dict(style="sea", color="#0d5e79", shallow="#2ea5a0", amplitude=0.12, roughness=0.17),
        ),
        assets=files,
        entities=props,
        circuit=params,
        bindings={"C": "view", "G": "pilot", "N": "boost"},
        rules=rules,
    )
    write("project.json", g)
    print("Circuit length", length, "entities", len(props))
    write(
        "route.json",
        [
            dict(op="step", buttons=["G"], frames=18500),
            dict(op="assert", check={"snapshot.won": True, "snapshot.state.lap": 3}),
        ],
    )
    write("lap.json", [dict(op="step", buttons=["G"], frames=4250)])
    write(
        "showcase.json",
        [
            dict(op="step", frames=n, **({"buttons": ["G" if i == 1 else "C"]} if i else {}))
            for i, n in enumerate([90, 750, 450, 360, 162, 708, 354, 438, 168, 900])
        ],
    )
    write("intro.json", [dict(op="step", frames=110), dict(op="step", buttons=["G"], frames=370)])


if __name__ == "__main__":
    main()
