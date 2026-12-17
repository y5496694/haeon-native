if bpy:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new("Mansung · Campus")
    mesh.from_pydata([(x, -z, y) for x, y, z in b.pos], [], b.faces)
    mesh.update()
    ob = bpy.data.objects.new("만승초등학교 · 교사와 운동장", mesh)
    bpy.context.collection.objects.link(ob)
    ob["haeon_export"] = True
    ob["haeon_obstacles"] = json.dumps(b.hit)
    mats = {}
    uv = mesh.uv_layers.new(name="Surface")
    for f, (k, c, p) in zip(mesh.polygons, b.attrib):
        if (k, c) not in mats:
            m = bpy.data.materials.new("Haeon_%02d_%02x%02x%02x" % (k, *c))
            m.diffuse_color = [(x / 255) ** 2.2 for x in c] + [1]
            m["surface"] = k
            mats[(k, c)] = len(mesh.materials)
            mesh.materials.append(m)
        f.material_index = mats[(k, c)]
        for i, co in zip(f.loop_indices, p):
            uv.data[i].uv = (co[0], 1 - co[1])
    # Editable reference ground, packed into the project for offline Blender use.
    if (R / "campus.jpg").exists():
        ground = bpy.data.meshes.new("운동장 · 지면")
        grid = np.frombuffer(
            gzip.decompress((R / "relief.gz").read_bytes()), "<i2"
        ).reshape(1025, 1025)
        verts = [
            (x, -z, int(grid[512 + 2 * z, 512 + 2 * x]) / 100)
            for z in range(-71, 186)
            for x in range(-152, 105)
        ]
        quads = [
            (v, v + 257, v + 258, v + 1)
            for z in range(256)
            for x in range(256)
            for v in [257 * z + x]
        ]
        ground.from_pydata(verts, [], quads)
        ground.update()
        floor = bpy.data.objects.new("만승초 · 지형과 운동장", ground)
        bpy.context.collection.objects.link(floor)
        layer = ground.uv_layers.new(name="UVMap")
        for item, loop in zip(layer.data, ground.loops):
            x, y, h = verts[loop.vertex_index]
            item.uv = (float(x + 152) / 256, float(y + 185) / 256)
        mat = bpy.data.materials.new("운동장")
        mat.use_nodes = True
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str((R / "campus.jpg").resolve()))
        tex.image.pack()
        tex.image.filepath = "//campus.jpg"
        mat.node_tree.links.new(
            tex.outputs["Color"],
            mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"],
        )
        ground.materials.append(mat)
        for material in mesh.materials:
            if material["surface"] in (8, 9, 14, 15, 16, 17):
                asset = (
                    "signage.png"
                    if material["surface"] == 8
                    else "clockface.png"
                    if material["surface"] == 9
                    else "crest.png"
                )
                material.use_nodes = True
                graph = material.node_tree
                sign = graph.nodes.new("ShaderNodeTexImage")
                sign.image = bpy.data.images.load(str((R / asset).resolve()))
                sign.image.pack()
                graph.links.new(
                    sign.outputs["Alpha"],
                    graph.nodes.get("Principled BSDF").inputs["Alpha"],
                )
                k = material["surface"]
                if k >= 14:
                    coord = graph.nodes.new("ShaderNodeTexCoord")
                    transform = graph.nodes.new("ShaderNodeMapping")
                    transform.inputs["Scale"].default_value = (0.5, 0.5, 1)
                    transform.inputs["Location"].default_value = (
                        0.5 if k in (15, 17) else 0.0,
                        0.0 if k >= 16 else 0.5,
                        0.0,
                    )
                    graph.links.new(coord.outputs["UV"], transform.inputs["Vector"])
                    graph.links.new(transform.outputs["Vector"], sign.inputs["Vector"])
                graph.links.new(
                    sign.outputs["Color"],
                    graph.nodes.get("Principled BSDF").inputs["Base Color"],
                )
            if material["surface"] != 22:
                continue
            material["bake_color"] = tuple(material.diffuse_color[:3])
            material.diffuse_color = (0.066, 0.135, 0.043, 1)
            material.use_nodes = True
            n = material.node_tree
            tex = n.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(
                str((R / "canopy.png").resolve()), check_existing=True
            )
            tex.image.pack()
            node = n.nodes.get("Principled BSDF")
            n.links.new(tex.outputs["Color"], node.inputs["Base Color"])
            n.links.new(tex.outputs["Alpha"], node.inputs["Alpha"])
        for im in bpy.data.images:
            if im.packed_file:
                im.filepath = "//" + im.name
    from mathutils import Vector

    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            region = space.region_3d
            region.view_distance = 126
            region.view_location = (-6, -16, 5)
            region.view_rotation = Vector((-29, 98, -31)).to_track_quat("-Z", "Y")
            region.view_perspective = "PERSP"
            space.overlay.show_overlays = False
            space.shading.type = "SOLID"
            space.shading.color_type = "TEXTURE"
            space.shading.show_cavity = True
            space.shading.show_shadows = True
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str((R / "Mansung.blend").resolve()))
    b.pos = [(v.co.x, v.co.z, -v.co.y) for v in mesh.vertices]
b.write("school")
