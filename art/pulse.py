"""Rebuild the original Pulse collection library using Blender in background mode.
Author in Blender metres. +Y into the scene, Z up. Keep collection origins intact.
"""

from math import cos, pi, sin
from pathlib import Path

import bpy

out = Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
materials = {}


def mat(key, hexcol, metal=0.0, rough=0.42, light=0):
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    color = tuple((int(hexcol[t : t + 2], 16) / 255) ** 2.2 for t in (0, 2, 4)) + (1,)
    b.inputs["Base Color"].default_value = color
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = color
    if light:
        b.inputs["Emission Color"].default_value = color
        b.inputs["Emission Strength"].default_value = light
    materials[key] = m


mat("rubber", "222932", 0.08, 0.63)
mat("black", "303943", 0.65, 0.27)
mat("edge", "67727B", 0.89, 0.24)
mat("alloy", "BFCACD", 0.85, 0.22)
mat("ivory", "E4E3D8", 0.37, 0.28)
mat("sand", "AE9976", 0.46, 0.39)
mat("amber", "FF741C", 0.27, 0.37)
mat("blue", "284866", 0.44, 0.32)
mat("screen", "091D27", 0.17, 0.19)
mat("light", "5FFAFF", 0.12, 0.16, 1)
mat("signal", "FF471C", 0.14, 0.25, 1)
mat("tube", "FFF6DF", 0.15, 0.29, 1)
mat("stripes", "E8C460", 0.36, 0.41)
mat("glass", "174858", 0.68, 0.13)
mat("teal", "35898D", 0.36, 0.3)
X = (pi / 2, 0, 0)
Y = (0, pi / 2, 0)


def finish(k, r=0, rot=(0, 0, 0)):
    obj = bpy.context.object
    obj.data.materials.append(materials[k])
    if obj.type != "MESH":
        bpy.ops.object.convert(target="MESH")
    if r:
        mod = obj.modifiers.new("Edge roll", "BEVEL")
        mod.width = r
        mod.segments = 3
        mod.harden_normals = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        normals = obj.modifiers.new("Panel normals", "WEIGHTED_NORMAL")
        bpy.ops.object.modifier_apply(modifier=normals.name)
    obj.rotation_euler = rot
    return obj


def box(k, p, d, r=0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=p)
    bpy.context.object.scale = d
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(k, r, rot)


def disc(k, p, r, d, rot=X, b=0.0, n=48):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=d, location=p)
    return finish(k, b, rot)


def ring(k, p, r, d, rot=X):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=r, minor_radius=d, major_segments=64, minor_segments=8, location=p
    )
    return finish(k, 0, rot)


def letters(k, txt, p, h, rot=X):
    bpy.ops.object.text_add(location=p)
    a = bpy.context.object.data
    a.body = txt
    a.align_x = "CENTER"
    a.align_y = "CENTER"
    a.size = h
    a.space_character = 1.13
    a.extrude = h * 0.009
    a.resolution_u = 3
    return finish(k, 0, rot)


def wire(k, points, d):
    curve = bpy.data.curves.new("Loom", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = d
    curve.bevel_resolution = 2
    s = curve.splines.new("BEZIER")
    s.bezier_points.add(len(points) - 1)
    for pt, co in zip(s.bezier_points, points):
        pt.co = co
        pt.handle_left_type = pt.handle_right_type = "AUTO"
    obj = bpy.data.objects.new("Cable", curve)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    finish(k)


def save(name):
    objects = list(bpy.context.scene.collection.objects)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    o = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.name = name
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    col.objects.link(o)
    bpy.context.scene.collection.objects.unlink(o)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    folder = out.parent / "examples/Pulse/assets"
    folder.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(folder / (name + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_animations=False,
    )
    o.select_set(False)


for alt in [False, True]:
    key = "light" if not alt else "signal"
    shell = "sand" if not alt else "ivory"
    brand = "V E G A" if not alt else "N O V A"
    box("rubber", (0, 0.0, -0.01), (0.253, 0.198, 0.177), 0.035)
    box(shell, (0, 0.018, 0.001), (0.257, 0.173, 0.174), 0.028)
    box("black", (0, -0.074, 0), (0.236, 0.06, 0.151), 0.021)
    box("edge", (0, -0.093, -0.006), (0.219, 0.033, 0.125), 0.013)
    box("rubber", (0, -0.1, -0.005), (0.211, 0.028, 0.117), 0.012)
    box("screen", (-0.013, -0.113, -0.005), (0.156, 0.009, 0.097), 0.005)
    letters(key, brand, (-0.014, -0.118, 0.022), 0.023)
    letters("ivory", "SPECTRAL   /   02" if alt else "LUMEN   /   01", (-0.014, -0.118, -0.003), 0.009)
    for i in range(16):
        box(
            key if i < 12 else "edge",
            (-0.072 + i * 0.0077, -0.118, -0.028),
            (0.005, 0.001, 0.007 + 0.006 * (1 + sin(0.84 * i))),
            0.0003,
        )
    for s in [-1, 1]:
        for z in [-0.049, 0.04]:
            disc("alloy", (0.096 * s, -0.115, z), 0.0037, 0.002, X, 0.0004, 12)
            box("black", (0.096 * s, -0.1162, z), (0.004, 0.0004, 0.001), 0, (0, 0.6, 0))
    for i in range(3):
        disc("black", (0.082, -0.116, 0.022 - 0.023 * i), 0.009, 0.007, X, 0.001)
        disc(key if i == 1 else "edge", (0.082, -0.12, 0.022 - 0.023 * i), 0.005, 0.002)
    for i in range(9):
        box("rubber", (-0.127, -0.042 + i * 0.011, -0.008), (0.009, 0.006, 0.073), 0.002)
    for x in [-0.078, 0.078]:
        disc("black", (x, 0, 0.089), 0.032, 0.018, (0, 0, 0), 0.003)
        disc("edge", (x, 0, 0.101), 0.027, 0.009, (0, 0, 0), 0.002)
        disc("rubber", (x, 0, 0.106), 0.024, 0.005, (0, 0, 0), 0.001)
        for i in range(16):
            a = i * pi / 8
            box(
                "ivory" if i % 4 else "amber",
                (x + 0.023 * sin(a), 0.023 * cos(a), 0.109),
                (0.0015, 0.006, 0.001),
                0,
                (0, 0, -a),
            )
    if alt:
        for x in [-0.061, 0.061]:
            disc("blue", (x, 0.132, 0.0), 0.062, 0.116, X, 0.009)
            ring(key, (x, 0.181, 0.0), 0.058, 0.003)
        box("ivory", (0, 0.026, 0.119), (0.126, 0.04, 0.081), 0.012)
        box("screen", (0, 0.003, 0.119), (0.108, 0.01, 0.069), 0.006)
        for i in range(3):
            ring(key, (0, -0.003, 0.119), 0.009 * (i + 1), 0.00065)
    else:
        disc("black", (0, 0.14, 0.02), 0.094, 0.107, X, 0.008)
        for i in range(4):
            ring("edge" if i != 2 else key, (0, 0.107 + i * 0.022, 0.02), 0.094, 0.003)
        disc("black", (0, 0.003, 0.101), 0.044, 0.104, X, 0.005)
        disc("glass", (0, -0.051, 0.101), 0.035, 0.006)
        ring("edge", (0, -0.054, 0.101), 0.037, 0.004)
        ring(key, (0, -0.055, 0.101), 0.026, 0.0014)
        ring("rubber", (0, -0.069, 0.101), 0.042, 0.009)
        disc(key, (0, -0.055, 0.101), 0.003, 0.001)
    wire(
        "amber" if not alt else "teal",
        [(-0.121, 0.05, 0.03), (-0.151, 0.036, 0.044), (-0.16, -0.063, -0.021), (-0.114, -0.079, -0.079)],
        0.005,
    )
    box("rubber", (0.0, 0.015, -0.145), (0.213, 0.16, 0.134), 0.028)
    save("nova" if alt else "vega")
    box(shell, (0, 0, 0), (0.204, 0.103, 0.053), 0.009)
    box("black", (0, -0.041, 0), (0.194, 0.03, 0.044), 0.005)
    box(key, (0, -0.057, 0), (0.118, 0.005, 0.008), 0.001)
    for x in [-0.078, 0.078]:
        box("amber", (x, -0.054, 0), (0.018, 0.01, 0.026), 0.002)
    save("novaCell" if alt else "vegaCell")

# Optical scoring plates and centre markings, viewed along +Y
disc("black", (0, 0.044, 0), 0.81, 0.127, X, 0.028, 64)
disc("alloy", (0, -0.022, 0), 0.76, 0.018, X, 0.005, 64)
disc("screen", (0, -0.036, 0), 0.72, 0.017, X, 0.006, 64)
for i, r in enumerate([0.72, 0.64, 0.47, 0.31, 0.17]):
    ring("signal" if i == 0 or i == 4 else "ivory", (0, -0.048, 0), r, 0.021 if i == 0 else 0.006)
disc("signal", (0, -0.05, 0), 0.147, 0.007)
for i in range(32):
    a = i * pi / 16
    box(
        "tube" if i % 4 else "signal",
        (0.595 * sin(a), -0.048, 0.595 * cos(a)),
        (0.016, 0.008, 0.12 if i % 4 == 0 else 0.042),
        0,
        (0, a, 0),
    )
save("plate")
# Structural gantry repeated at 5 m intervals
for s in [-1, 1]:
    x = 8.1 * s
    box("black", (x, 0, 3.45), (0.36, 0.46, 6.9), 0.025)
    for y in [-0.25, 0.25]:
        box("edge", (x, y, 3.5), (0.52, 0.06, 7), 0.009)
    box("amber", (x, -0.29, 1.3), (0.52, 0.025, 0.46))
    for z in [0.22, 0.42, 2.1, 5.9]:
        for h in [-0.15, 0.15]:
            disc("alloy", (x + h, -0.29, z), 0.039, 0.036, X, 0.002, 6)
    for i in range(3):
        disc("amber" if i == 0 else "edge", ((7.48 - i * 0.18) * s, 2.5, 5.34), 0.078, 4.99, X, 0, 16)
    box("edge", (6.7 * s, 2.5, 5.21), (0.16, 4.91, 0.19), 0.024)
    box("tube", (6.7 * s, 2.5, 5.107), (0.109, 4.55, 0.029), 0.01)
    box("black", (6.91 * s, 0, 5.24), (0.22, 0.26, 3.69), 0.012, (0, -s * 0.64, 0))
    wire("black", [(5 * s, 0, 6.2), (6 * s, 2.5, 5.38), (5 * s, 5, 6.2)], 0.026)
for z in [6, 6.87]:
    box("edge", (0, 0, z), (16.5, 0.36, 0.14), 0.01)
for i in range(-8, 8):
    box("edge", (i + 0.5, 0, 6.44), (0.09, 0.18, 1.29), 0.006, (0, (-1) ** i * 0.88, 0))
save("truss")
for lane in range(5):
    x = 3 * (lane - 2)
    box("black", (x, 0, 0), (2.86, 0.19, 1.06), 0.065)
    box("blue", (x, -0.09, 0), (2.74, 0.046, 0.96), 0.025)
    box("amber", (x - 1.26, -0.12, 0), (0.096, 0.02, 0.89))
    letters("tube", f"0{lane + 1}", (x - 0.61, -0.118, 0.0), 0.77)
    letters("ivory", "SECTOR", (x + 0.61, -0.12, 0.14), 0.162)
    for j in range(7):
        box("signal" if j < 3 else "edge", (x + 0.22 + j * 0.13, -0.122, -0.146), (0.092, 0.014, 0.105))
save("signs")
library = out.parent / "examples/Pulse/art"
library.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(library / "Pulse.blend"), compress=True)
