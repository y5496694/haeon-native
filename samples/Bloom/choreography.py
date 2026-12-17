"""Animate the field rig. Game coordinates Y up, Z forward, right hand on -X."""

import itertools
import struct
from bisect import bisect_right
from math import acos, atan2, cos, degrees, pi, sin, sqrt

import mocap
from motion_glb import channels, compose, encode, read_model, zxy


def ease(u):
    t = min(1.0, max(0.0, u))
    return t * t * (3 - 2 * t)


def mix(a, b, w):
    return a + w * (b - a)


def orient(x=0, y=0, z=0):
    return compose(zxy(0, 0, y), zxy(z, x, 0))


def blend(a, b, t):
    if sum(i * j for i, j in zip(a, b)) < 0:
        b = [-i for i in b]
    v = [mix(i, j, t) for i, j in zip(a, b)]
    norm = sqrt(sum(i * i for i in v))
    return tuple(i / norm for i in v)


def take():
    data = mocap.read(mocap.DIR / "stock/09_01.json.gz", "09_01", 120)

    def pose(row):
        q = channels(
            {
                j["name"]: zxy(*row[3 + i * 3 : 6 + i * 3])
                for i, j in enumerate(data["joints"])
            }
        )
        q["hips"] = (row[0] + 0.02, row[1] - 0.103, 0)
        return q

    return [pose(f) for f in data["frames"]]


def animate(action, t, run):
    phase = t * 2 * pi
    breath = sin(phase)
    a = action
    if action not in ("Ready", "Run"):
        return performance(action, t)
    if a == "Run":
        breath = 0.0
    p = performance("Flourish", 0)
    p["hips"] = (0.014 * breath, 0.902 + 0.008 * breath, 0)
    p["Thorax"] = orient(-4 + 1.7 * breath, 4, 1.4 * breath)
    p["Head"] = orient(3 + breath, 12 + 4 * breath, -3 + breath)
    p["Arm-1"] = orient(0, -14, 52 + breath * 3)
    p["Wrist-1"] = orient(6, -4, 21 + 4 * breath)
    opening = 0.88
    if a == "Run":
        # One complete stride, with the two ends cross-faded over the next landing.
        f = t * 85 + 8
        i = int(f)

        def sample(j, name):
            v, b = run[j][name], run[j + 1][name]
            if name == "hips":
                return tuple(mix(x, y, f - i) for x, y in zip(v, b))
            return blend(v, b, f - i)

        for name in run[0]:
            if name.startswith(("Arm", "Wrist", "Elbow", "Clavicle")):
                continue
            v = sample(i, name)
            if i >= 85:
                u = sample(i - 85, name)
                k = ease((f - 85) / 8)
                v = (
                    tuple(mix(x, y, k) for x, y in zip(v, u))
                    if name == "hips"
                    else blend(v, u, k)
                )
            p[name] = v
        for side in (-1, 1):
            n = str(side)
            pump = cos(phase - 0.2) * side
            p["Arm" + n] = compose(
                orient(-pump * 38 + 11), orient(0, -side * 4, -side * 70)
            )
            p["Elbow" + n] = orient(0, -side * (45 + 12 * pump), 0)
        opening = 0.30
    for i in range(16):
        p[f"Rib{i:02d}"] = orient(0, 0, (i - 7.5) * 8.88 * opening)
    return p


# Contact time is shared with the combat simulation. The pelvis leads the
# shoulders, then the forearm and fan catch up to the sweep.
def performance(a, t):
    hit = {
        "Flourish": 10 / 27,
        "Reverse": 11 / 28,
        "Spin": 16 / 39,
        "Gale": 15 / 41,
        "Mist": 0.3,
        "Bloom": 24 / 72,
    }[a]

    def beat(start, peak, fall, end):
        return ease((t - start) / (peak - start)) * (
            1 - ease((t - fall) / (end - fall))
        )

    def strike(lag):
        x = t - lag
        wind = ease(x / (hit * 0.53))
        swing = ease((x - hit * 0.51) / (hit * 0.79))
        recover = ease((x - hit * 1.33) / (1 - hit * 1.33))
        return -wind + 2 * swing - recover

    rev = a in ("Reverse", "Gale")
    turn = a in ("Spin", "Bloom")
    burst = a == "Bloom"
    dash = a == "Mist"
    magic = a in ("Bloom", "Gale")
    direction = -1 if rev else 1
    coil = strike(-0.05) * direction
    torque = strike(0.002) * direction
    cut = strike(0.042) * direction
    tip = strike(0.087) * direction
    load = beat(0, hit * 0.55, hit * 0.62, hit * 1.31)
    reach = beat(hit * 0.26, hit * 0.94, hit * 1.32, 0.94)
    engaged = beat(0, hit * 0.58, hit * 1.24, 1)
    settle = beat(0.53, 0.74, 0.77, 1)
    leap = sin(pi * max(0, min(1, (t - 0.17) / 0.61))) ** 1.4 if turn else 0.0
    if dash:
        coil = torque = cut = tip = reach = 0
        engaged = beat(0, 0.24, 0.56, 1)
    yaw = -13 + coil * (11 if turn else 22)
    bank = -3 * coil - 3 * reach
    thrust = reach * 0.093 - load * 0.049
    h = (
        0.902
        - 0.089 * load
        - 0.043 * settle
        - 0.044 * reach
        + leap * (0.58 if burst else 0.318)
    )
    if dash:
        h = 0.902 - 0.18 * engaged
    x = 0.057 * coil + 0.024 * reach
    arc = 360 * ease((t - 0.098) / 0.669) if turn else 0.0
    # Two distinct directions, an ascending backhand and a broad turn.
    lift = reach * (-33 if rev else 27)
    if magic:
        lift = -32 * load + 19 * reach - 32 * settle
    p = {
        "hips": (x, h, thrust),
        "Voyager": orient(
            2 + 5 * load + 6 * reach + 13 * engaged * dash, yaw + arc, bank
        ),
        "Spine": orient(
            3 + 8 * load - 5 * leap + 12 * dash * engaged, -5 + 14 * coil, -6 * torque
        ),
        "Thorax": orient(
            -4 - 8 * leap + 3 * reach, 4 + 25 * torque, -5 * torque + 2 * settle
        ),
        "Neck": orient(-4 + load * 2 - 6 * reach, 1 - 12 * coil, -1),
        "Head": orient(
            3 + load - 6 * leap - 9 * dash * engaged,
            12 - 20 * coil - 13 * torque + 10 * cut,
            -3 + 7 * torque,
        ),
        "Clavicle-1": orient(0, 9 * torque, -6 * engaged),
        "Clavicle1": orient(0, 6 * torque, -2 * load),
        "Arm-1": orient(
            -13 * reach,
            -14 + 44 * engaged + 57 * cut - 63 * dash * engaged,
            52 - 39 * engaged + lift,
        ),
        "Elbow-1": orient(
            -12 - 12 * reach,
            28 + 38 * load - 18 * reach + 19 * settle,
            3 - 17 * load + 6 * cut,
        ),
        "Wrist-1": orient(
            6 - 43 * reach - 9 * tip,
            -4 + 23 * tip,
            21 - 11 * reach + 12 * tip - 14 * load,
        ),
        "Arm1": orient(
            11 * load,
            -12 + 38 * torque + 56 * engaged * dash,
            -61 + 38 * engaged + 17 * leap,
        ),
        "Elbow1": orient(
            -9 - 12 * reach, -32 - 34 * load + 21 * reach, 7 - 12 * torque
        ),
        "Wrist1": orient(-5 + 18 * torque, -7 - 11 * reach, -12 - 14 * cut),
        "Solstice": orient(-6 + 12 * tip, 3 + 6 * cut, 6 + 16 * tip),
    }
    for i in range(16):
        opened = 0.88 - 0.41 * load + 0.12 * reach - 0.53 * engaged * dash
        p[f"Rib{i:02d}"] = orient(0, 0, (i - 7.5) * 8.88 * opened)
    # Analytic two-bone plant with staggered feet. Pull the trailing heel
    # up through takeoff and fold the off leg while turning.
    for s in [-1, 1]:
        n = str(s)
        trail = 1 if s < 0 else 0
        toe = 0.16 * s + 0.046 * reach * s - thrust
        heel = 0.118 + leap * (0.21 if trail else 0.067) + 0.10 * trail * reach
        drop = max(0.38, h - 0.009 - heel - leap * (0.58 if burst else 0.318))
        lane = 0.17 * s - x
        rad = yaw * pi / 180
        side = lane * cos(rad) - toe * sin(rad) - 0.098 * s
        fwd = lane * sin(rad) + toe * cos(rad)
        length = min(0.844, sqrt(drop * drop + side * side + fwd * fwd))
        knee = degrees(
            acos(
                max(
                    -1,
                    min(
                        1, (length * length - 0.432**2 - 0.413**2) / (2 * 0.432 * 0.413)
                    ),
                )
            )
        )
        bend = degrees(atan2(fwd, drop))
        hip = -0.49 * knee - bend - 3 - 7 * load - 6 * reach - 11 * leap
        p["Thigh" + n] = orient(
            hip, 7 * s - yaw * 0.33, degrees(atan2(side, drop)) - bank
        )
        p["Knee" + n] = orient(knee)
        p["Ankle" + n] = orient(
            -hip - knee - 4 + 25 * trail * reach + 14 * leap, 5 * s, 2 * s
        )
    return p


def closeup(model, src, accessor):
    # Resample the original performance on the field skeleton. Preserve
    # lid fit and iris translation as well as rotations and folding fan scale.
    original, binary = read_model(src)
    take = original["animations"][0]
    ids = {node["name"]: i for i, node in enumerate(model["nodes"])}
    clip = {"name": "PetalVow", "channels": [], "samplers": []}
    keys = [
        (0, 7.075),
        (26, 7.405),
        (53, 7.758),
        (74, 7.993),
        (93, 8.166),
        (110, 8.344),
        (128, 8.663),
        (144, 9.022),
    ]

    def timestamp(i):
        for (a, s), (b, e) in itertools.pairwise(keys):
            if i <= b:
                return mix(s, e, (i - a) / (b - a))

    def records(n):
        a = original["accessors"][n]
        offset = original["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get(
            "byteOffset", 0
        )
        dim = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        return list(
            struct.iter_unpack(
                f"<{dim}f", binary[offset : offset + dim * 4 * a["count"]]
            )
        )

    time = accessor([(i / 60,) for i in range(145)], "SCALAR")
    for channel in take["channels"]:
        dst = channel["target"]
        name = original["nodes"][dst["node"]]["name"]
        prop = dst["path"]
        mapping = take["samplers"][channel["sampler"]]
        frames = records(mapping["input"])
        values = records(mapping["output"])
        if len(values) <= 2 and name[:3] not in (
            "Lid",
            "Eye",
            "Und",
            "Bro",
            "Jaw",
            "Smi",
            "Che",
        ):
            continue
        rows = []
        for i in range(145):
            t = timestamp(i)
            j = max(0, min(len(frames) - 2, bisect_right(frames, (t,)) - 1))
            w = max(0, min(1, (t - frames[j][0]) / (frames[j + 1][0] - frames[j][0])))
            a, b = values[j : j + 2]
            row = (
                blend(a, b, w)
                if prop == "rotation"
                else tuple(mix(u, v, w) for u, v in zip(a, b))
            )
            if prop == "rotation":
                if name == "Thorax":
                    row = compose(
                        row,
                        orient(
                            0,
                            -7 * ease(i / 44) + 23 * ease((i - 108) / 36),
                            -3 * sin(i * pi / 144),
                        ),
                    )
                if name == "Solstice":
                    row = compose(
                        row, orient(-9 * sin(i * pi / 144), 0, 12 * sin(i * pi / 72))
                    )
            rows.append(row)
        clip["channels"].append(
            {
                "sampler": len(clip["samplers"]),
                "target": {"node": ids[name], "path": prop},
            }
        )
        clip["samplers"].append(
            {
                "input": time,
                "output": accessor(rows, "VEC4" if prop == "rotation" else "VEC3"),
                "interpolation": "LINEAR",
            }
        )
    model["animations"].append(clip)


def bake(src):
    model, buf = read_model(src)
    model["extras"]["haeonMotion"]["start"] = 0
    nodes = model["nodes"]
    ids = {v["name"]: i for i, v in enumerate(nodes) if "name" in v}
    # Preserve the sculpted grip, facial expression and finger curl from Blender.
    old = model["animations"].pop()
    for ch in old["channels"]:
        dst = ch["target"]
        node = nodes[dst["node"]]
        if not node["name"].startswith(
            ("Finger", "Thumb", "Lid", "Brow", "Eye", "Jaw", "Smile", "Cheek", "Under")
        ):
            continue
        acc = model["accessors"][old["samplers"][ch["sampler"]]["output"]]
        off = model["bufferViews"][acc["bufferView"]].get("byteOffset", 0) + acc.get(
            "byteOffset", 0
        )
        node[dst["path"]] = struct.unpack_from(
            "<4f" if dst["path"] == "rotation" else "<3f", buf, off
        )

    def accessor(rows, typ):
        start = len(buf)
        for v in rows:
            buf.extend(struct.pack(f"<{len(v)}f", *v))
        model["bufferViews"].append(
            {"buffer": 0, "byteOffset": start, "byteLength": len(buf) - start}
        )
        acc = {
            "bufferView": len(model["bufferViews"]) - 1,
            "componentType": 5126,
            "count": len(rows),
            "type": typ,
        }
        if typ == "SCALAR":
            acc.update(min=[0], max=list(rows[-1]))
        model["accessors"].append(acc)
        return len(model["accessors"]) - 1

    run = take()
    for name, steps in {
        "Ready": 180,
        "Run": 40,
        "Flourish": 27,
        "Reverse": 28,
        "Spin": 39,
        "Gale": 41,
        "Mist": 21,
        "Bloom": 72,
    }.items():
        frames = [animate(name, i / steps, run) for i in range(steps + 1)]
        time = accessor([(i / 60,) for i in range(steps + 1)], "SCALAR")
        anim = {"name": name, "samplers": [], "channels": []}
        for joint in frames[0]:
            move = joint == "hips"
            values = [f[joint] for f in frames]
            target = {
                "node": ids["Voyager" if move else joint],
                "path": "translation" if move else "rotation",
            }
            anim["channels"].append(
                {"sampler": len(anim["samplers"]), "target": target}
            )
            anim["samplers"].append(
                {
                    "input": time,
                    "output": accessor(values, "VEC3" if move else "VEC4"),
                    "interpolation": "LINEAR",
                }
            )
        model["animations"].append(anim)
    closeup(model, src.parents[1] / "Haryeon/assets/dancer.glb", accessor)
    return encode(model, buf)
