"""Describe the runtime constraints and skin groups embedded in Haryeon's GLB.

The Haeon C++ core integrates these chains after the primary animation has been sampled.
No cloth or strand transform is stored in the exported clip.
"""

import json
import struct

from mathutils import Vector as V

# Spring frequency, drag, wind gain, contact radius, maximum bend.
TUNING = {
    "tail": (11.65, 6.8, 1.29, 0.042, 0.62),
    "ribbon": (13.4, 7.2, 1.83, 0.014, 0.58),
    "fringe": (25.0, 11.6, 0.88, 0.002, 0.23),
    "bang": (34.0, 13.0, 0.71, 0.002, 0.124),
    "drop": (19.0, 8.0, 0.49, 0.005, 0.45),
    "coat": (14.2, 7.6, 1.61, 0.018, 0.5),
    "skirt": (21.0, 10.0, 1.07, 0.014, 0.39),
    "sleeve": (16.4, 8.2, 1.31, 0.013, 0.49),
}
CONTACTS = {
    "tail": [0, 1],
    "drop": [0],
    "fringe": [0],
    "bang": [],
    "ribbon": [0, 1, 2, 3],
    "coat": [2, 3],
    "skirt": [2, 3],
    "sleeve": [1, 2, 3],
}


class Strip:
    def __init__(self, joint, prefix, base, points, kind, seed):
        self.path = list(map(V, points))
        self.kind = kind
        self.names = [joint(prefix + str(i), base, p) for i, p in enumerate(self.path)]
        self.n = len(self.path) - 1
        assert min((p - q).length for p, q in zip(self.path, self.path[1:])) > 0.0001

    def __call__(self, t, u=0):
        k = min(self.n - 0.000001, max(0, t * self.n))
        i = int(k)
        return {self.names[i]: 1 - (k - i), self.names[i + 1]: k - i}

    def settings(self):
        kind = self.kind
        item = dict(
            nodes=self.names,
            kind=kind,
            contact=CONTACTS[kind],
            tuning=TUNING[kind],
            cloth=kind in {"coat", "sleeve", "skirt"},
            buoyancy={
                "tail": 8.72,
                "sleeve": 3.6,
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
                    * (1.17 if kind == "coat" else 1.12)
                    for s in (-1, 1)
                ],
            ]
        return item


def write_rig(path, strips):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    rig = {
        "start": 252,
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
