"""Rebuild the original skinned automaton and paged relief with the standard library."""

import json
import math
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cli"))
from haeon import blank
from virtual import build


def rig(file, lateral=False):
    binary = bytearray()
    views = []
    streams = []

    def stream(rows, typ, code="f"):
        rows = list(rows)
        raw = b"".join(struct.pack("<" + str(len(row)) + code, *row) for row in rows)
        views.append(dict(buffer=0, byteOffset=len(binary), byteLength=len(raw)))
        binary.extend(raw)
        binary.extend(bytes(-len(binary) % 4))
        desc = dict(
            bufferView=len(views) - 1,
            componentType=5126 if code == "f" else 5123,
            count=len(rows),
            type=typ,
        )
        if typ in ("SCALAR", "VEC3") and code == "f":
            desc.update(min=list(map(min, zip(*rows))), max=list(map(max, zip(*rows))))
        streams.append(desc)
        return len(streams) - 1

    # Segment dimensions in bind space, with smooth normals and different shell materials.
    parts = [([], [], [], []) for j in range(4)]

    def oval(joint, material, x, y, z, w, h, d):
        points, normals, joints, indices = parts[material]
        start = len(points)
        for i in range(13):
            lat = (i / 12 - 0.5) * math.pi
            for j in range(20):
                t = math.pi * j / 10
                a, b, c = math.cos(lat) * math.cos(t), math.sin(lat), math.cos(lat) * math.sin(t)
                points.append([x + a * w, y + b * h, z + c * d])
                n = [a / w, b / h, c / d]
                normals.append([v / math.hypot(*n) for v in n])
                joints.append([joint, 0, 0, 0])
                if i:
                    l = start + (i - 1) * 20 + j
                    r = start + (i - 1) * 20 + (j + 1) % 20
                    indices.extend([l, l + 20, r, r, l + 20, r + 20])

    for x in (0, 1, 2):
        oval(x, 1, x, 1, 0, 0.19, 0.19, 0.19)
    for x in (0, 1):
        oval(x, 0, x + 0.5, 1, 0, 0.4, 0.145, 0.16)
        oval(x, 2, x + 0.5, 1, 0.138, 0.29, 0.063, 0.035)
    oval(2, 0, 2.17, 1, 0, 0.2, 0.22, 0.14)
    for y in (0.87, 0.98, 1.09, 1.2):
        oval(2, 1, 2.36, y, 0, 0.14, 0.05, 0.066)
    oval(3, 0, -0.4, 0.89, 0, 0.42, 0.53, 0.28)
    oval(3, 1, -0.4, 0.48, 0, 0.28, 0.32, 0.23)
    oval(3, 1, -0.4, 1.33, 0, 0.16, 0.22, 0.17)
    oval(3, 0, -0.4, 1.61, 0, 0.34, 0.32, 0.3)
    oval(3, 1, -0.35, 1.62, 0.21, 0.32, 0.174, 0.15)
    for x in (-0.43, -0.25):
        oval(3, 3, x, 1.66, 0.351, 0.033, 0.053, 0.024)
    for i in range(13):
        x = -0.34 + (i - 6) * 0.012
        oval(3, 3, x, 1.55, 0.34, 0.009, 0.009, 0.009)
    oval(3, 2, -0.4, 1, 0.237, 0.22, 0.21, 0.068)
    oval(3, 3, -0.4, 1, 0.302, 0.084, 0.084, 0.022)
    for side, x in enumerate((-0.6, -0.2)):
        oval(4 + side, 1, x, 0.32, 0, 0.116, 0.18, 0.115)
        oval(6 + side, 2, x, 0.235, 0, 0.12, 0.09, 0.116)
        oval(6 + side, 1, x, 0.15, 0, 0.101, 0.13, 0.099)
        oval(6 + side, 0, x, 0.07, 0.05, 0.15, 0.081, 0.21)
    oval(3, 1, -0.84, 0.96, 0, 0.18, 0.18, 0.18)
    oval(3, 0, -0.86, 0.64, 0, 0.145, 0.35, 0.16)
    oval(3, 1, -0.86, 0.36, 0, 0.155, 0.166, 0.156)
    prim = []
    for mat, (p, n, j, k) in enumerate(parts):
        attrs = dict(
            POSITION=stream(p, "VEC3"),
            NORMAL=stream(n, "VEC3"),
            JOINTS_0=stream(j, "VEC4", "H"),
            WEIGHTS_0=stream([[1, 0, 0, 0]] * len(j), "VEC4"),
        )
        blink = []
        smile = []
        for x, y, z in p:
            eye = mat == 3 and y > 1.59
            lip = mat == 3 and 1.47 < y < 1.59
            blink.append([0, -0.95 * (y - 1.66) if eye else 0, 0])
            smile.append(
                [0.35 * (x + 0.34) if lip else 0, 9 * (x + 0.34) ** 2 if lip else 0, 0.004 if lip else 0]
            )
        targets = [dict(POSITION=stream(rows, "VEC3")) for rows in (blink, smile)]
        prim.append(
            dict(
                attributes=attrs,
                indices=stream(((v,) for v in k), "SCALAR", "H"),
                material=mat,
                targets=targets,
            )
        )
    inverse = stream(
        (
            [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -x, -y, 0, 1]
            for x, y in [
                (0, 1),
                (1, 1),
                (2, 1),
                (0, 0),
                (-0.6, 0.44),
                (-0.2, 0.44),
                (-0.6, 0.235),
                (-0.2, 0.235),
            ]
        ),
        "MAT4",
    )
    nodes = [
        dict(name="Shoulder", translation=[0, 1, 0], children=[1]),
        dict(name="Elbow", translation=[1, 0, 0], children=[2]),
        dict(name="Wrist", translation=[1, 0, 0]),
        dict(name="Base", children=[0, 5, 6]),
        dict(name="Ceramic", mesh=0, skin=0),
        dict(name="HipL", translation=[-0.6, 0.44, 0], children=[7]),
        dict(name="HipR", translation=[-0.2, 0.44, 0], children=[8]),
        dict(name="KneeL", translation=[0, -0.205, 0]),
        dict(name="KneeR", translation=[0, -0.205, 0]),
    ]
    times = stream([[0], [0.5], [1]], "SCALAR")

    def animation(name, angles, cubic):
        data = []
        for degrees in angles:
            t = math.radians(degrees) * 0.5
            q = [0, 0, math.sin(t), math.cos(t)]
            data.extend([[0] * 4, q, [0] * 4] if cubic else [q])
        sample = dict(
            input=times, output=stream(data, "VEC4"), interpolation="CUBICSPLINE" if cubic else "LINEAR"
        )
        return dict(
            name=name, channels=[dict(sampler=0, target=dict(node=0, path="rotation"))], samplers=[sample]
        )

    clips = [
        animation("Idle", [0, 0, 0], False),
        animation("Stand", [-72, -69, -72], False),
        animation("Lift", [0, 40, 0], True),
        animation("Wave", [0, -30, 0], False),
    ]

    def track(clip, node, path, times, values, typ, mode="LINEAR"):
        clip["channels"].append(dict(sampler=len(clip["samplers"]), target=dict(node=node, path=path)))
        clip["samplers"].append(
            dict(
                input=stream(((v,) for v in times), "SCALAR"),
                output=stream(values, typ),
                interpolation=mode,
            )
        )

    for clip in clips:
        # Cubic glTF weights are packed by key, tangent/value/tangent, then by target index.
        keys = []
        for blink, smile in [(0, 0), (0, 0.6), (1, 1), (0, 1), (0, 0)]:
            keys.extend([[0], [0], [blink], [smile], [0], [0]])
        track(clip, 4, "weights", [0, 0.38, 0.46, 0.55, 1], keys, "SCALAR", "CUBICSPLINE")
    locomotion = [("Walk", 1, 0.8, 0.58), ("Run", 2.25, 0.56, 0.93)]
    if lateral:
        locomotion.extend([("Left", -1, 0.8, 0.43), ("Right", 1, 0.8, 0.43)])
    for name, pace, length, angle in locomotion:
        side_step = name in ("Left", "Right")
        clip = dict(name=name, channels=[], samplers=[])
        keys = [i * length / 24 for i in range(25)]
        phase = [t / length * math.tau for t in keys]
        track(
            clip,
            3,
            "translation",
            keys,
            [
                [t * pace if side_step else 0, 0.03 * math.sin(2 * a) ** 2, 0 if side_step else t * pace]
                for a, t in zip(phase, keys)
            ],
            "VEC3",
        )
        for side in range(2):
            anim = [a + side * math.pi for a in phase]
            hip = [-angle * math.cos(a) - 0.16 for a in anim]
            knee = [0.22 + angle * 1.25 * max(0, -math.sin(a)) for a in anim]
            for node, values in [(5 + side, hip), (7 + side, knee)]:
                track(
                    clip,
                    node,
                    "rotation",
                    keys,
                    [
                        [0, 0, math.sin(-pace * v / 2), math.cos(v / 2)]
                        if side_step and node < 7
                        else [math.sin(v / 2), 0, 0, math.cos(v / 2)]
                        for v in values
                    ],
                    "VEC4",
                )
        track(
            clip,
            0,
            "rotation",
            keys,
            [
                [0, 0, math.sin(-0.62 + 0.09 * math.cos(a)), math.cos(-0.62 + 0.09 * math.cos(a))]
                for a in phase
            ],
            "VEC4",
        )
        clips.append(clip)
    colors = [[0.72, 0.77, 0.76], [0.024, 0.034, 0.04], [0.93, 0.26, 0.04], [0.06, 0.83, 1]]
    materials = [
        dict(
            pbrMetallicRoughness=dict(baseColorFactor=col + [1], roughnessFactor=0.32, metallicFactor=0.25)
        )
        for col in colors
    ]
    doc = dict(
        asset=dict(version="2.0"),
        scene=0,
        scenes=[dict(nodes=[3, 4])],
        nodes=nodes,
        animations=clips,
        materials=materials,
        skins=[dict(joints=[0, 1, 2, 3, 5, 6, 7, 8], inverseBindMatrices=inverse, skeleton=3)],
        meshes=[dict(primitives=prim, weights=[0, 0], extras={"targetNames": ["Blink", "Smile"]})],
        buffers=[dict(byteLength=len(binary))],
        bufferViews=views,
        accessors=streams,
    )
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    file.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(binary), len(header), b"JSON")
        + header
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )


def studio(folder):
    assets = folder / "assets"
    assets.mkdir(parents=True)
    rig(assets / "arm.glb")
    n = 128
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        src = Path(tmp) / "wave.obj"
        with src.open("w", encoding="ascii") as f:
            for j in range(n + 1):
                for i in range(n + 1):
                    x, y = i * 14 / n - 7, j * 7 / n
                    z = 0.16 * math.sin(5 * x + 2 * y) + 0.15 * math.cos(5 * math.hypot(x, y - 3))
                    f.write(f"v {x} {y} {z}\n")
            for j in range(n):
                for i in range(n):
                    k = 1 + j * (n + 1) + i
                    f.write(f"f {k} {k + 1} {k + n + 2} {k + n + 1}\n")
        print(build(src, assets / "wave.hvg", 256))
    game = blank("Studio / Kinematics")
    game["world"].update(
        spawn=[0, 0.05, 4.5],
        look=[-6, 0],
        geometryPages=12,
        pixelError=8,
        far=1500,
        sun=[-0.45, 0.8, 0.52],
        ambient="#bfdaee",
    )
    game["hud"]["objective"] = "F  /  Lift       G  /  Reach       H  /  Rest"
    game["assets"] = dict(arm="assets/arm.glb", wave="assets/wave.hvg")
    game["materials"].update(
        blue=dict(color="#24465b", metal=0.47, roughness=0.43),
        line=dict(color="#45d4eb", glow=2),
        dark=dict(color="#152330", metal=0.7, roughness=0.2),
    )
    game["entities"].update(
        relief=dict(kind="virtual", mat="blue", asset="wave", at=[0, 0, -2.4]),
        bot=dict(
            kind="model",
            asset="arm",
            clip="Idle",
            at=[-0.55, 0.24, 0],
            animator=[dict(when=dict(lift=True), clip="Lift", fade=24), dict(clip="Idle", fade=16)],
        ),
        platform=dict(kind="box", at=[0, 0.11, 0], size=[4.8, 0.22, 1.7], mat="dark", body="static"),
        strip=dict(kind="box", at=[0, 0.13, 0.852], size=[4.5, 0.02, 0.01], mat="line"),
    )
    for j in (-1, 1):
        game["entities"]["edge" + str(j + 1)] = dict(
            kind="box", at=[j * 2.8, 2, -1.9], size=[0.06, 4, 0.06], mat="line"
        )
    game["state"] = dict(lift=False)
    game["bindings"] = dict(F="lift", G="reach", H="rest")
    ik = dict(op="ik", id="bot", root=0, mid=1, tip=2, target=[1, 2, 0], pole=[1, 0, 0])
    game["rules"] = dict(
        up=dict(on="lift", actions=[dict(ik, weight=0), dict(op="set", key="lift", value=True)]),
        reach=dict(on="reach", actions=[ik]),
        down=dict(on="rest", actions=[dict(ik, weight=0), dict(op="set", key="lift", value=False)]),
    )
    route = [
        dict(op="geometry"),
        dict(op="step", buttons=["F"], frames=30),
        dict(op="pose", id="bot"),
        dict(op="step", buttons=["G"], frames=12),
        dict(op="pose", id="bot"),
    ]
    for file, doc in [("project", game), ("route", route)]:
        (folder / (file + ".json")).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf8")


def stride(folder):
    (folder / "assets").mkdir(parents=True, exist_ok=True)
    rig(folder / "assets/arm.glb", lateral=True)
    game = blank("Stride / Motion search")
    game["world"].update(
        spawn=[0, 0.05, 5.5], look=[-9, 0], sun=[0.6, 0.7, 0.35], ambient="#b7ceee", fog=0.013
    )
    game["assets"] = dict(arm="assets/arm.glb")
    game["hud"]["objective"] = "F  WALK    G  RUN    H  HOLD    J  SMILE    K  BLINK    L  DIAGONAL"
    game["materials"].update(
        navy=dict(color="#193045", roughness=0.66),
        line=dict(color="#4eedff", glow=1.8),
        paint=dict(color="#de7636", metal=0.2, roughness=0.41),
        glass=dict(color="#4a6577", roughness=0.19, metal=0.83),
    )
    items = game["entities"]
    items["ground"].update(mat="navy", size=[60, 1, 40])
    items["bot"] = dict(
        kind="model",
        asset="arm",
        at=[-2.4, 0.02, -1.1],
        rot=[0, 52, 0],
        clip="Stand",
        blendSpace=dict(
            points=[
                dict(clip=name, at=xy)
                for name, xy in [
                    ("Stand", [0, 0]),
                    ("Walk", [0, 1]),
                    ("Run", [0, 2.25]),
                    ("Left", [-1, 0]),
                    ("Right", [1, 0]),
                ]
            ],
            faces=[[0, 1, 3], [1, 2, 3], [0, 4, 1], [1, 4, 2]],
            markers=[dict(phase=0.25, event="footL"), dict(phase=0.75, event="footR")],
        ),
        motionSet=dict(root=3, joints=[5, 6, 7, 8, 2], clips=["Stand", "Walk", "Run"], stride=3),
    )
    items["wall"] = dict(kind="box", mat="glass", at=[0, 3, -4], size=[42, 8, 0.5])
    for i in range(-12, 13):
        items["stripe" + str(i + 12)] = dict(
            kind="box", mat="line" if i % 4 == 0 else "navy", at=[i * 1.2, 2, -3.71], size=[0.035, 7, 0.05]
        )
        items["mark" + str(i + 12)] = dict(
            kind="box", mat="paint", at=[i, 0.004, 0.92], size=[0.041, 0.008, 0.56 if i % 5 == 0 else 0.25]
        )
    for i in range(2):
        items["border" + str(i)] = dict(
            kind="box", mat="line", at=[0, 0.005, -1.3 + i * 2.6], size=[52, 0.009, 0.029]
        )
    game["bindings"] = dict(F="walk", G="run", H="stop", J="joy", K="blink", L="diagonal")
    game["state"] = dict(plants=0, foot="none")
    game["rules"]["diagonal"] = dict(on="diagonal", actions=[dict(op="blend", id="bot", input=[0.5, 0.5])])
    for side in ("L", "R"):
        game["rules"]["plant" + side] = dict(
            on="foot" + side,
            target="bot",
            actions=[dict(op="add", key="plants", value=1), dict(op="set", key="foot", value=side)],
        )
    for name, speed in [("walk", 1), ("run", 2.25), ("stop", 0)]:
        game["rules"][name] = dict(
            on=name, actions=[dict(op="match", id="bot", velocity=[0, 0, speed], fade=9)]
        )
    for name, index in [("joy", 1), ("blink", 0)]:
        game["rules"][name] = dict(
            on=name,
            actions=[
                dict(op="morph", id="bot", node=4, index=index, weight=1, fade=3),
                dict(op="after", event="end" + name, frames=10 if index == 0 else 90),
            ],
        )
        game["rules"]["end" + name] = dict(
            on="end" + name, actions=[dict(op="morph", id="bot", node=4, index=index)]
        )
    blend = [
        dict(op="blend", id="bot", input=[0.5, 0.5]),
        dict(op="step", frames=36),
        dict(op="pose", id="bot"),
        dict(op="inspect", id="bot"),
        dict(op="blend", id="bot", input=[-0.25, 1.25]),
        dict(op="step", frames=34),
        dict(op="pose", id="bot"),
        dict(op="inspect", id="bot"),
        dict(op="state"),
    ]
    (folder / "blend.json").write_text(json.dumps(blend, indent=2) + "\n", encoding="utf8")
    route = []
    for button, frames in [("F", 60), ("G", 60), ("H", 15), ("J", 9)]:
        route.extend(
            [
                dict(op="step", buttons=[button], frames=frames),
                dict(op="pose", id="bot"),
                dict(op="inspect", id="bot"),
            ]
        )
    for file, doc in [("project", game), ("route", route)]:
        (folder / (file + ".json")).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    (stride if "--stride" in sys.argv else studio)(Path(sys.argv[1]))
