"""Bake CMU stock and newly imported 105_18 with Haeon's retargeter."""

import sys, json, gzip, math, numpy as np, struct
from pathlib import Path
from scipy.spatial.transform import Rotation as Rot

here = Path(__file__).resolve().parent
home = here.parents[2]
sys.path.insert(0, str(home / "cli"))
from motion_glb import attach, read_model, encode

out = here.parent / "assets"
src = out / "bind.glb"
for take, label, first, end, yaw in [
    ("07_01", "Walk", 21, 153, 0),
    ("09_01", "Run", 56, 146, 0),
    ("140_06", "Idle", 5, 235, 88),
    ("15_06", "Reach", 94, 195, 0),
    ("16_01", "Jump", 89, 213, 0),
    ("105_18", "Sneak", 430, 1500, 180),
]:
    f = home / "motion/stock" / (take + ".json.gz")
    if not f.exists():
        f = next((home / ".haeon/mocap").rglob(take + ".json.gz"))
    data = json.load(gzip.open(f))
    rows = np.array(data["frames"], float)
    rows[:, 5] = (rows[:, 5] - yaw + 180) % 360 - 180
    if label == "Sneak":
        first, end = min(
            ((i, j) for i in range(480, 850, 2) for j in range(i + 205, i + 395, 2)),
            key=lambda pair: np.linalg.norm(rows[pair[0], 3:] - rows[pair[1], 3:]),
        )
    rows = rows[first : end + 1 : 2]
    rows[:, (0, 2)] = 0
    if label not in ["Reach", "Jump"]:
        blend = min(12, len(rows) // 4)
        rows[-blend:, 3:] += np.linspace(0, 1, blend)[:, None] * (
            rows[0, 3:] - rows[-1, 3:]
        )
    print(label, first, end, len(rows))
    tmp = here.parent / "assets/actor.glb"
    tmp.write_bytes(attach(src, label, data["joints"], rows.tolist(), 60))
    model, buf = read_model(tmp)
    clips = model["animations"][-1]

    def stream(idx):
        acc = model["accessors"][idx]
        view = model["bufferViews"][acc["bufferView"]]
        return np.frombuffer(
            buf, "<f4", acc["count"] * int(acc["type"][-1]), view["byteOffset"]
        ).reshape(acc["count"], -1)

    nodes = model["nodes"]
    ids = {n["name"]: i for i, n in enumerate(nodes)}
    tracks = {
        nodes[c["target"]["node"]]["name"]
        + c["target"]["path"]: stream(clips["samplers"][c["sampler"]]["output"])
        for c in clips["channels"]
    }
    h = tracks["Voyagertranslation"]
    # Match foot contact to this skeleton. Gameplay supplies the airborne trajectory.
    for i in range(len(rows)):
        feet = []
        for s in ["1", "-1"]:
            r = Rot.from_quat(tracks["Voyagerrotation"][i])
            p = np.zeros(3)
            for n in ["Thigh", "Knee", "Ankle"]:
                p += r.apply(nodes[ids[n + s]]["translation"])
                r = r * Rot.from_quat(tracks[n + s + "rotation"][i])
            feet.extend([(p + r.apply([0, -0.083, z]))[1] for z in [-0.08, 0.175]])
        h[i, 1] = -min(feet) + (
            0.035 * math.sin(i * 4 * math.pi / (len(rows) - 1)) ** 2
            if label == "Run"
            else 0
        )
    tmp.write_bytes(encode(model, buf))
    src = tmp


# The three street residents share the same rig. Reuse the aligned walk take.
for k in range(3):
    npc = out / ("local" + str(k) + ".glb")
    gm, gb = read_model(npc)
    gm.pop("animations", None)
    npc.write_bytes(encode(gm, gb))
    d = json.load(gzip.open(home / "motion/stock/07_01.json.gz"))
    r = np.array(d["frames"][21:154:2])
    r[:, (0, 2)] = 0
    npc.write_bytes(attach(npc, "Walk", d["joints"], r.tolist(), 60))
