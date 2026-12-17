"""Add CMU motion to the Y-up, +Z facing Haeon character armature."""

import json
import math
import struct

from spec import require


def product(a, b):
    x, y, z, w = a
    i, j, k, s = b
    return (
        w * i + x * s + y * k - z * j,
        w * j - x * k + y * s + z * i,
        w * k + x * j - y * i + z * s,
        w * s - x * i - y * j - z * k,
    )


def compose(*rotations):
    q = (0.0, 0.0, 0.0, 1.0)
    for delta in rotations:
        q = product(q, delta)
    return q


def zxy(z, x, y):
    a, b, c = (math.radians(v) / 2 for v in (z, x, y))
    return compose(
        (0, 0, math.sin(a), math.cos(a)),
        (math.sin(b), 0, 0, math.cos(b)),
        (0, math.sin(c), 0, math.cos(c)),
    )


def channels(source):
    # The CMU upper arm is along X. Thigh and shin are splayed 20 degrees
    # in the bind pose. Conjugate the knee to prevent a lateral bend.
    s = source
    result = {
        "Voyager": s["root"],
        "Spine": s["lowerback"],
        "Thorax": compose(s["upperback"], s["thorax"]),
        "Neck": compose(s["lowerneck"], s["upperneck"]),
        "Head": s["head"],
    }
    for side, sign in [("l", 1), ("r", -1)]:
        suffix = str(sign)
        hip = zxy(20 * sign, 0, 0)
        undo = zxy(-20 * sign, 0, 0)
        result["Thigh" + suffix] = compose(s[side + "hipjoint"], s[side + "femur"], hip)
        result["Knee" + suffix] = compose(undo, s[side + "tibia"], hip)
        result["Ankle" + suffix] = compose(undo, s[side + "foot"])
        result["Clavicle" + suffix] = s[side + "clavicle"]
        result["Arm" + suffix] = s[side + "humerus"]
        result["Elbow" + suffix] = s[side + "radius"]
        result["Wrist" + suffix] = compose(s[side + "wrist"], s[side + "hand"])
    return result


def read_model(path):
    raw = path.read_bytes()
    magic, version, size, count, tag = struct.unpack_from("<4sIII4s", raw)
    require(
        (magic, version, size, tag) == (b"glTF", 2, len(raw), b"JSON"),
        "Expected binary glTF 2.0",
    )
    gltf = json.loads(raw[20 : 20 + count])
    length, tag = struct.unpack_from("<I4s", raw, count + 20)
    require(
        tag == b"BIN\0"
        and count + 28 + length == len(raw)
        and len(gltf["buffers"]) == 1
        and "uri" not in gltf["buffers"][0],
        "Use one embedded buffer",
    )
    require(
        all("uri" not in f for f in gltf.get("images", [])),
        "Embed image textures before applying",
    )
    return gltf, bytearray(raw[count + 28 :])


def encode(gltf, buf):
    gltf["buffers"][0]["byteLength"] = len(buf)
    js = json.dumps(
        gltf, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()
    js += b" " * (-len(js) % 4)
    return (
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(js) + len(buf), len(js), b"JSON")
        + js
        + struct.pack("<I4s", len(buf), b"BIN\0")
        + buf
    )


def attach(path, label, joints, frames, fps, rename=None):
    model, buf = read_model(path)
    names = rename or {}
    require(isinstance(names, dict), "Joint map must be an object")
    animations = model.setdefault("animations", [])
    require(
        label.strip() and all(a.get("name") != label for a in animations),
        "Choose a unique clip name with --name",
    )
    nodes = model["nodes"]
    ids = {nodes[k].get("name"): k for skin in model["skins"] for k in skin["joints"]}
    tracks = {}
    for row in frames:
        pose = channels(
            {j["name"]: zxy(*row[3 + i * 3 : 6 + i * 3]) for i, j in enumerate(joints)}
        )
        for n, q in pose.items():
            values = tracks.setdefault(n, [])
            if values and sum(x * y for x, y in zip(values[-1], q)) < 0:
                q = tuple(-x for x in q)
            values.append(q)

    require(set(names) <= set(tracks), "Unknown joint alias")
    mapping = {k: ids.get(names.get(k, k)) for k in tracks}
    require(
        None not in mapping.values() and len(set(mapping.values())) == len(mapping),
        "Rig needs Haeon humanoid joints or a matching --mapping JSON",
    )
    for k in mapping.values():
        node = nodes[k]
        require(
            "matrix" not in node
            and math.dist(node.get("rotation", [0, 0, 0, 1]), [0, 0, 0, 1]) < 0.0002
            and math.dist(node.get("scale", [1, 1, 1]), [1, 1, 1]) < 0.0002,
            "Use a T pose with identity local joint axes and applied scale",
        )

    def add(data, kind):
        start = len(buf)
        for row in data:
            buf.extend(struct.pack("<" + "f" * len(row), *row))
        model["bufferViews"].append(
            dict(buffer=0, byteOffset=start, byteLength=len(buf) - start)
        )
        acc = dict(
            bufferView=len(model["bufferViews"]) - 1,
            componentType=5126,
            count=len(data),
            type=kind,
        )
        if kind == "SCALAR":
            acc.update(min=[0], max=[data[-1][0]])
        model["accessors"].append(acc)
        return len(model["accessors"]) - 1

    time = add([(i / fps,) for i in range(len(frames))], "SCALAR")
    clip = dict(name=label, channels=[], samplers=[])

    def write(key, attr, values, kind):
        samp = len(clip["samplers"])
        clip["samplers"].append(
            dict(input=time, output=add(values, kind), interpolation="LINEAR")
        )
        clip["channels"].append(
            dict(sampler=samp, target=dict(node=mapping[key], path=attr))
        )

    for name, values in tracks.items():
        write(name, "rotation", values, "VEC4")
    base = nodes[mapping["Voyager"]].get("translation", [0, 0, 0])
    lengths = {j["name"]: math.hypot(*j["tip"]) for j in joints}
    leg = sum(
        math.hypot(*nodes[mapping[n]]["translation"]) for n in ("Knee1", "Ankle1")
    )
    scale = leg / (lengths["lfemur"] + lengths["ltibia"])
    initial = frames[0]
    write(
        "Voyager",
        "translation",
        [[base[i] + (f[i] - initial[i]) * scale for i in range(3)] for f in frames],
        "VEC3",
    )
    animations.append(clip)
    return encode(model, buf)
