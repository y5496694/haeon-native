"""Bake edited meshes from the open Blender file into Haeon flight."""

import bpy
from pathlib import Path
import json, os, sys

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
os.chdir(root)
from model import Geo

b = Geo()
graph = bpy.context.evaluated_depsgraph_get()
for obj in bpy.context.scene.objects:
    if obj.type != "MESH" or not obj.get("haeon_export"):
        continue
    source = obj.evaluated_get(graph)
    mesh = source.to_mesh()
    uv = mesh.uv_layers.active
    b.hit.extend(json.loads(obj.get("haeon_obstacles", "[]")))
    for poly in mesh.polygons:
        mat = mesh.materials[poly.material_index] if mesh.materials else None
        color = mat.get("bake_color", mat.diffuse_color[:3]) if mat else [0.5, 0.5, 0.5]
        rgb = [round(255 * max(0, min(1, c)) ** (1 / 2.2)) for c in color]
        pts, coords = [], []
        for loop in poly.loop_indices:
            v = source.matrix_world @ mesh.vertices[mesh.loops[loop].vertex_index].co
            pts.append((v.x, v.z, -v.y))
            u, v = uv.data[loop].uv if uv else (0, 1)
            coords.append((u, 1 - v))
        if len(pts) > 4:
            raise ValueError(
                "Triangulate faces with more than four vertices before export"
            )
        b.face(pts, rgb, mat.get("surface", 0) if mat else 0, coords)
    source.to_mesh_clear()
if not b.pos or not b.hit:
    raise ValueError("Select a Mansung .blend with haeon_export and haeon_obstacles")
b.write("school")
