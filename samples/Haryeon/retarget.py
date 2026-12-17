"""Read calibrated Vicon skeletons in the CMU ASF/AMC subset, Y-up."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as R


def apply(matrix, vec):
    return np.einsum("...ij,...j->...i", matrix, vec)


def inv(m):
    return m.swapaxes(-1, -2)


def xyz(deg):
    return R.from_euler("xyz", deg, degrees=True).as_matrix()


def read(base, name):
    source = Path(base)
    subject = name.split("_")[0]
    text = (source / (subject + ".asf")).read_text("ascii")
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
    for line in tree.split("begin")[1].split("end")[0].strip().splitlines():
        parent, *children = line.split()
        for b in children:
            offset, cs, axes = bones[b]
            angles = np.zeros((frames, 3))
            if axes:
                angles[:, axes] = np.array(seq[b], float)
            # Acclaim specifies row vectors. Here transformations act on columns.
            rotation[b] = rotation[parent] @ cs @ xyz(angles) @ cs.T
            positions[b] = positions[parent] + apply(rotation[b], offset)
    return positions, rotation


def yaw(m):
    return np.rad2deg(np.unwrap(np.arctan2(m[:, 0, 2], m[:, 2, 2])))


def limb(p, r, side):
    a = p[side + "clavicle"]
    b = p[side + "humerus"]
    c = p[side + "wrist"]
    basis = inv(r["thorax"])
    length = np.linalg.norm(a[0] - b[0]) + np.linalg.norm(c[0] - b[0])
    return apply(basis, b - a) / length, apply(basis, c - a) / length


# Inputs are the unmodified CMU archive files, not exported BVH conversions.


SOURCES = {
    "05.asf": "bbdd4ba5c6807a5c036ebd2e4e23028c6097d36f557cb30a3f49d158aad07aa1",
    "05_02.amc": "a866b7931ba3ca5cd7ca5d154c96d03d447ae4fce870fbfcd1004446cbba6e7e",
    "15.asf": "70693bac5f31e3b0892c398fb08b52da7b4c00003f55ce57e36ab58e63d93960",
    "15_06.amc": "c52ee51b89065e67e5fac3b7393e97de3d4eda77966c1af56f85a97e923182ac",
}


def euler(m):
    return np.rad2deg(np.unwrap(R.from_matrix(m).as_euler("xyz"), axis=0))


def direction(a):
    return a / np.maximum(np.linalg.norm(a, axis=1)[:, None], 1.0e-8)


def collect(folder, clip, start, stop):
    p, r = read(folder, clip)
    # Trim before unwrapping. Orient in pelvis-heading space, leaving pitch
    # and bank, then fit the limbs in the actor's local anatomical frames.
    p = {n: v[start - 1 : stop] for n, v in p.items()}
    r = {n: v[start - 1 : stop] for n, v in r.items()}
    heading = yaw(r["root"])
    zeros = np.zeros_like(heading)
    flat = xyz(np.c_[zeros, -heading, zeros])
    tracks = {
        "pelvis": euler(flat @ r["root"]),
        "travel": (p["root"] - p["root"][0]) * (0.0254 / 0.45),
        "back": euler(inv(r["root"]) @ r["thorax"]),
        "neck": euler(inv(r["thorax"]) @ r["head"]),
    }
    tracks["pelvis"][:, 1] = heading
    for side in ("l", "r"):
        # The CMU radius is split across radius and wrist, and hand/toe
        # markers are noisy. Resolve the two segments by their endpoints.
        elbow, wrist = limb(p, r, side)
        tracks[side + "wrist"] = wrist
        tracks[side + "elbow"] = elbow
        if clip == "05_02":
            upper = direction(p[side + "femur"] - p[side + "hipjoint"])
            lower = direction(p[side + "tibia"] - p[side + "femur"])
            v = apply(inv(r["root"]), upper)
            tracks[side + "leg"] = np.degrees(
                np.c_[
                    -np.arcsin(np.clip(v[:, 2], -1, 1)),
                    np.arctan2(v[:, 0], -v[:, 1]),
                    np.arccos(np.clip((upper * lower).sum(axis=1), -1, 1)),
                ]
            )
    # Only the time-trimmed, body-relative performance features are shipped.
    return dict(
        clip=clip,
        first=start,
        last=stop,
        hz=120,
        tracks={
            n: gaussian_filter1d(a, 2.35, axis=0, mode="nearest").round(6).tolist()
            for n, a in tracks.items()
        },
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "directory", type=Path, help="folder with the four original CMU files"
    )
    ap.add_argument(
        "--out", type=Path, default=Path(__file__).with_name("performance.json")
    )
    args = ap.parse_args()
    for file, expected in SOURCES.items():
        if hashlib.sha256((args.directory / file).read_bytes()).hexdigest() != expected:
            raise ValueError("CMU source hash mismatch: " + file)
    take = {
        "source": "https://mocap.cs.cmu.edu/",
        "sha256": SOURCES,
        "spin": collect(args.directory, "05_02", 500, 829),
        "offer": collect(args.directory, "15_06", 3354, 3541),
    }
    args.out.write_text(json.dumps(take, separators=(",", ":")) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
