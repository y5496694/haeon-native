"""Run only inside Blender, with auto-execution disabled."""

import json
import sys
from pathlib import Path

import bpy

jobs = Path(sys.argv[sys.argv.index("--") + 1])
for dest, collection in json.loads(jobs.read_text(encoding="utf8")):
    if collection:
        objects = bpy.data.collections[collection].all_objects
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        if not bpy.context.selected_objects:
            raise RuntimeError("Empty collection")
    result = bpy.ops.export_scene.gltf(
        filepath=dest,
        export_format="GLB",
        export_yup=True,
        use_selection=bool(collection),
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_animations=True,
        export_cameras=False,
        export_lights=False,
    )
    if "FINISHED" not in result:
        raise RuntimeError(str(result))
