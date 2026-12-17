"""Describe the runtime constraints and skin groups embedded in Haryeon's GLB.

The Haeon C++ core integrates these chains after the primary animation has been sampled.
No cloth or strand transform is stored in the exported clip.
"""

import json
import struct

from mathutils import Vector as V

# Spring frequency, drag, wind gain, contact radius, maximum bend.
TUNING = {
    "tail": (10.15, 9.25, 1.03, 0.042, 0.74),
    "ribbon": (11.24, 8.95, 1.52, 0.014, 0.71),
    "fringe": (25.0, 11.6, 0.88, 0.002, 0.23),
    "bang": (34.0, 13.0, 0.71, 0.002, 0.124),
    "drop": (18.7, 10.25, 0.51, 0.005, 0.45),
    "coat": (12.95, 10.2, 1.33, 0.018, 0.609),
    "skirt": (17.9, 12.24, 1.06, 0.014, 0.46),
    "sleeve": (11.62, 10.27, 1.17, 0.013, 0.605),
}
CONTACTS = {
    "tail": [0, 1, 4, 5, 6, 7],
    "drop": [0],
    "fringe": [0],
    "bang": [],
    "ribbon": [0, 1, 2, 3],
    "coat": [2, 3, 8, 9],
    "skirt": [2, 3],
    "sleeve": [1, 2, 3, 6, 7],
}


class Strip:
    def __init__(self, joint, prefix, base, points, kind, seed):
        self.path = list(map(V, points))
        self.kind = kind
        self.seed = seed
        self.names = [joint(prefix + str(i), base, p) for i, p in enumerate(self.path)]
        self.n = len(self.path) - 1
        assert min((p - q).length for p, q in zip(self.path, self.path[1:])) > 0.0001

    def __call__(self, t, u=0):
        k = min(self.n - 0.000001, max(0, t * self.n))
        i = int(k)
        return {self.names[i]: 1 - (k - i), self.names[i + 1]: k - i}

    def settings(self):
        kind = self.kind
        # Keep the three tracks of one sleeve coherent. Long locks lag behind
        # the short ones and light ribbon ends have less rotational resistance.
        freq, drag, wind, radius, limit = TUNING[kind]
        length = sum((b - a).length for a, b in zip(self.path, self.path[1:]))
        if kind == "tail":
            gain = max(0.86, min(1.18, (0.94 / length) ** 0.48))
            freq *= gain * (1 + 0.024 * ((self.seed * 3) % 5 - 2))
            drag *= gain**0.46
            limit *= gain**-0.42
        elif kind in ("coat", "ribbon"):
            gain = max(0.88, min(1.14, (0.475 / length) ** 0.26))
            freq *= gain
            drag *= gain**0.45
            wind *= 1 + 0.028 * ((self.seed * 5) % 7 - 3)
        item = dict(
            nodes=self.names,
            kind=kind,
            contact=CONTACTS[kind],
            tuning=(freq, drag, wind, radius, limit),
            cloth=kind in {"coat", "sleeve", "skirt"},
            buoyancy={
                "tail": 8.72,
                "sleeve": 6.20,
                "coat": 9.2,
                "skirt": 6.5,
                "bang": 8.1,
                "ribbon": 8.8,
            }.get(kind, 3.8),
        )
        if kind in ("coat", "skirt"):
            x, _, z = self.path[0]
            front = min(1.0, max(0.0, (z + 0.012) / 0.092))
            item["lift"] = [
                "Thigh-1",
                "Thigh1",
                *[
                    min(1, max(0.0, (s * x + 0.158) / 0.154))
                    * front
                    * (0.96 if kind == "coat" else 1.065)
                    for s in (-1, 1)
                ],
            ]
        return item


def constraints(strips):
    # Couple like stations across the width of each sleeve. Bias ties resist shear.
    # Unilateral limits separate adjacent hair bundles without locking their tips.
    links = []

    def seam(a, b, k, slack):
        for p, q in zip(a.names[1:], b.names[1:]):
            links.append(dict(a=p, b=q, stiffness=k, slack=slack))
        if a.kind == "sleeve":
            for p, q in zip(a.names[1:-1], b.names[2:]):
                links.append(dict(a=p, b=q, stiffness=0.085, slack=0.11))
            for p, q in zip(a.names[2:], b.names[1:-1]):
                links.append(dict(a=p, b=q, stiffness=0.085, slack=0.11))

    sleeves = [s for s in strips if s.kind == "sleeve"]
    for j in range(0, len(sleeves), 3):
        mid, back, front = sleeves[j : j + 3]
        seam(mid, back, 0.29, 0.045)
        seam(mid, front, 0.29, 0.045)
        seam(back, front, 0.12, 0.16)
    pleats = [s for s in strips if s.kind == "skirt"]
    for i, p in enumerate(pleats):
        seam(p, pleats[i - 1], 0.18, 0.102)
    locks = [s for s in strips if s.kind == "tail"]
    for i, p in enumerate(locks):
        for j, q in enumerate(locks[:i]):
            for k in range(2, 8):
                for z in range(max(2, k - 1), min(8, k + 2)):
                    gap = (0.101 if i < 4 else 0.046) * (1.0 - 0.63 * (k / 7) ** 2)
                    links.append(
                        dict(a=p.names[k], b=q.names[z], clearance=gap, stiffness=0.22)
                    )
    return links


def write_rig(path, strips):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    rig = {
        "start": 252,
        "links": constraints(strips),
        "capsules": [
            dict(
                a="Head",
                b="Head",
                offsetA=[0, 0.078, 0],
                offsetB=[0, 0.174, -0.018],
                r=0.087,
            ),
            dict(
                a="Spine",
                b="Neck",
                offsetA=[0, 0.037, 0],
                offsetB=[0, -0.072, 0],
                r=0.124,
            ),
            *[dict(a=f"Thigh{s}", b=f"Knee{s}", r=0.083) for s in (-1, 1)],
            *[dict(a=f"Arm{s}", b=f"Elbow{s}", r=0.061) for s in (-1, 1)],
            *[dict(a=f"Elbow{s}", b=f"Wrist{s}", r=0.041) for s in (-1, 1)],
            *[dict(a=f"Knee{s}", b=f"Ankle{s}", r=0.048) for s in (-1, 1)],
        ],
        "strips": [s.settings() for s in strips],
    }
    doc.setdefault("extras", {})["haeonMotion"] = rig
    names = {name for s in strips for name in s.names}
    assert names.issubset({node.get("name") for node in doc["nodes"]})
    for clip in doc["animations"]:
        # Blender can generate constant channels for unkeyed deformation joints.
        pairs = [
            (c, clip["samplers"][c["sampler"]])
            for c in clip["channels"]
            if doc["nodes"][c["target"]["node"]].get("name") not in names
        ]
        clip["channels"] = []
        clip["samplers"] = []
        for channel, sampler in pairs:
            channel["sampler"] = len(clip["samplers"])
            clip["channels"].append(channel)
            clip["samplers"].append(sampler)
    raw = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
    raw += b" " * (-len(raw) % 4)
    binary = data[20 + n :]
    path.write_bytes(
        struct.pack(
            "<4sIII4s", b"glTF", 2, 20 + len(raw) + len(binary), len(raw), b"JSON"
        )
        + raw
        + binary
    )
    print("RUNTIME", len(strips), len(names), flush=True)
    return doc
