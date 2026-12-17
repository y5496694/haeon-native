"""Calibrated CMU Acclaim import. Only new imports need SciPy."""

from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as R


def apply(matrix, vec):
    return np.einsum("...ij,...j->...i", matrix, vec)


def inv(m):
    return m.swapaxes(-1, -2)


def xyz(deg):
    return R.from_euler("xyz", deg, degrees=True).as_matrix()


def read(base, name, *, rig=False):
    source = Path(base)
    subject = name.split("_")[0]
    text = (source / (subject + ".asf")).read_text("ascii")
    scale = float(
        text.split(":units", 1)[1]
        .split(":documentation", 1)[0]
        .split("length", 1)[1]
        .split()[0]
    )
    data, tree = text.split(":hierarchy")
    bones = {}
    for entry in data.split(":bonedata")[1].split("begin")[1:]:
        d = {
            fields[0]: fields[1:]
            for line in entry.splitlines()
            if (fields := line.split())
        }
        if d["axis"][-1] != "XYZ":
            raise ValueError("expected XYZ")
        bones[d["name"][0]] = (
            np.array(d["direction"], float) * float(d["length"][0]),
            xyz(np.array(d["axis"][:3], float)),
            ["rx ry rz".split().index(k) for k in d.get("dof", [])],
        )
    seq = {}
    frames = 0
    for line in (source / (name + ".amc")).read_text("ascii").splitlines():
        line = line.strip()
        if not line or line[0] in "#:":
            continue
        key, *a = line.split()
        if key.isdigit():
            frames += 1
            if int(key) != frames:
                raise ValueError("gaps in AMC capture")
        else:
            seq.setdefault(key, []).append(a)
    root = np.array(seq["root"], float)
    if root.shape != (frames, 6):
        raise ValueError("bad root")
    positions = {"root": root[:, :3]}
    rotation = {"root": xyz(root[:, 3:])}
    parents = {}
    for line in tree.split("begin")[1].split("end")[0].strip().splitlines():
        parent, *children = line.split()
        for b in children:
            parents[b] = parent
            offset, cs, axes = bones[b]
            angles = np.zeros((frames, 3))
            if axes:
                angles[:, axes] = np.array(seq[b], float)
            # Acclaim specifies row vectors. Here transformations act on columns.
            rotation[b] = rotation[parent] @ cs @ xyz(angles) @ cs.T
            positions[b] = positions[parent] + apply(rotation[b], offset)
    if rig:
        return positions, rotation, parents, bones, 0.0254 / scale
    return positions, rotation


def encode(directory, name):
    """BVH pivots sit at the start of each ASF segment, not at its tip."""
    positions, rotation, parents, bones, unit = read(directory, name, rig=True)
    count = len(positions["root"])
    if not 2 <= count <= 120000:
        raise ValueError("expected 2..120000 frames")
    joints = []
    channels = [positions["root"] * unit]

    def walk(n):
        parent = parents.get(n)
        local = inv(rotation[parent]) @ rotation[n] if parent else rotation[n]
        angles = R.from_matrix(local).as_euler("ZXY", degrees=True)
        channels.append(angles)
        origin = bones[parent][0] * unit if parent and parent != "root" else np.zeros(3)
        tip = bones[n][0] * unit if n != "root" else np.zeros(3)
        joints.append(
            dict(
                name=n,
                parent=parent,
                offset=origin.round(8).tolist(),
                tip=tip.round(8).tolist(),
            )
        )
        for child in parents:
            if parents[child] == n:
                walk(child)

    walk("root")
    values = np.hstack(channels)
    if not np.isfinite(values).all() or len(joints) > 128:
        raise ValueError("invalid calibrated data")
    return joints, values.round(6).tolist()
