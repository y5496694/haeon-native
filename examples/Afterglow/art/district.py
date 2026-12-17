"""Rebuild the editable previsualisation from project.json. Real-time effects live in HLSL."""

import bpy, json, math
from pathlib import Path
from mathutils import Vector

A = Path(__file__).resolve().parent
p = json.loads((A.parent / "project.json").read_text(encoding="utf8"))


def clean():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0


def load(name):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_scene.gltf(filepath=str(A.parent / p["assets"][name]))
    return list(bpy.context.selected_objects)


clean()
load("actor")
for a in bpy.data.actions:
    a.use_fake_user = True
print("Actions", list(bpy.data.actions.keys()))
bpy.ops.wm.save_as_mainfile(filepath=str(A / "Performance.blend"), compress=True)
clean()
master = {}
for name, file in p["assets"].items():
    if (
        not file.endswith(".glb")
        or name in ["actor", "silver", "police", "taxi"]
        or name.startswith("local")
    ):
        continue
    obj = load(name)[0]
    master[name] = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
for mat in bpy.data.materials:
    key = "bind_" + mat.name.split(".")[0]
    spec = p["materials"].get(key)
    if not spec:
        continue
    node = mat.node_tree.nodes.get("Principled BSDF")
    if not node:
        continue
    node.inputs["Metallic"].default_value = spec["metal"]
    node.inputs["Roughness"].default_value = spec["roughness"]
    if spec.get("glow"):
        node.inputs["Emission Color"].default_value = node.inputs[
            "Base Color"
        ].default_value
        node.inputs["Emission Strength"].default_value = spec["glow"]
    if key == "bind_Sign":
        image = mat.node_tree.nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(
            str(A.parent / "assets/shops.png"), check_existing=True
        )
        mat.node_tree.links.new(image.outputs["Color"], node.inputs["Base Color"])
        mat.node_tree.links.new(image.outputs["Color"], node.inputs["Emission Color"])
scene = bpy.context.scene
cols = {}


def place(name, loc, rot=0, scale=(1, 1, 1)):
    col = (
        "Vehicles"
        if name in ["ember", "wheel"]
        else (
            "Harbour"
            if name.startswith(("stack", "depot", "gantry"))
            else "Architecture" if name.startswith(("house", "tower")) else "Street"
        )
    )
    if col not in cols:
        cols[col] = bpy.data.collections.new(col)
        scene.collection.children.link(cols[col])
    ob = bpy.data.objects.new(name, master[name])
    cols[col].objects.link(ob)
    x, y, z = loc
    ob.location = (x, -z, y)
    ob.rotation_euler.z = math.radians(rot)
    ob.scale = (scale[0], scale[2], scale[1])


for id, e in p["entities"].items():
    if id.startswith("car") or e.get("asset") not in master:
        continue
    place(e["asset"], e["at"], e["rot"][1], e.get("scale", [1, 1, 1]))
place("ember", (5.95, 0, 29.8))
for s in [-1, 1]:
    for v in [-1, 1]:
        place("wheel", (5.95 + s * 0.872, 0.36, 29.8 + 1.44 * v), 180 if s < 0 else 0)
for i, (origin, target) in enumerate(
    [
        ((3, -36.6, 1.8), (6, -29.8, 1.3)),
        ((39, -234, 70), (-30, -42, 4)),
        ((-69, -74, 8), (-118, -115, 15)),
    ]
):
    bpy.ops.object.camera_add(location=origin)
    cam = bpy.context.object
    cam.name = ["Haejin", "Overview", "Pier"][i]
    cam.rotation_euler = (
        (Vector(target) - Vector(origin)).to_track_quat("-Z", "Y").to_euler()
    )
    cam.data.lens = 28
    cam.data.clip_end = 1200
    if i == 0:
        scene.camera = cam
bpy.ops.object.light_add(type="SUN", location=(12, 0, 44))
sun = bpy.context.object
sun.data.energy = 2
sun.rotation_euler = (0.5, 0.3, 0.6)
world = scene.world = bpy.data.worlds.new("Blue hour")
world.use_nodes = True
world.node_tree.nodes.get("Background").inputs["Color"].default_value = (
    0.128,
    0.191,
    0.34,
    1,
)
bpy.ops.object.select_all(action="DESELECT")
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_perspective = "CAMERA"
        area.spaces.active.shading.color_type = "MATERIAL"
        area.spaces.active.clip_end = 1500
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(A / "Haejin.blend"), compress=True)
