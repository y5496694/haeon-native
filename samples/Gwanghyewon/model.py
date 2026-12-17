import math, struct, random, sys
from pathlib import Path
import gzip, json
import numpy as np
from math import sin, cos, pi

R = Path("gen")


class Geo:
    def __init__(self):
        self.pos = []
        self.faces = []
        self.attrib = []
        self.hit = []

    def face(self, p, c, k=0, uv=None):
        idx = len(self.pos)
        self.pos.extend(p)
        self.faces.append(tuple(range(idx, idx + len(p))))
        self.attrib.append((k, c, uv))

    def box(self, x, y, z, w, h, d, c, k=0, t=0, solid=False):
        u, v = cos(t), sin(t)
        pts = [
            (x + a * u - b * v, y + b0, z + a * v + b * u)
            for b0 in (-h * 0.5, h * 0.5)
            for a, b in (
                (-w * 0.5, -d * 0.5),
                (w * 0.5, -d * 0.5),
                (w * 0.5, d * 0.5),
                (-w * 0.5, d * 0.5),
            )
        ]
        for j in range(4):
            n = (j + 1) % 4
            self.face(
                [pts[j], pts[j + 4], pts[n + 4], pts[n]],
                c,
                k,
                [(0, 0), (0, h), ((d if j % 2 else w), h), ((d if j % 2 else w), 0)],
            )
        self.face(
            [pts[j] for j in [7, 6, 5, 4]], c, k, [(0, 0), (w, 0), (w, d), (0, d)]
        )
        if solid:
            self.hit.append([x, z, w * 0.5, d * 0.5, cos(t), sin(t), y + h * 0.5])

    def write(self, name):
        fs = self.faces
        p = np.array(self.pos, "f")
        ix = np.array([[f[0], f[1], f[2], f[-1]] for f in fs])
        n = np.cross(p[ix[:, 1]] - p[ix[:, 0]], p[ix[:, 2]] - p[ix[:, 0]])
        n /= np.maximum(0.00001, np.linalg.norm(n, axis=1))[:, None]
        ln = np.array([len(f) for f in fs])
        rev = np.repeat(np.arange(len(fs)), ln)
        out = np.zeros(
            len(p),
            dtype=np.dtype(
                [
                    ("xyz", "<f4", 3),
                    ("normal", "i1", 3),
                    ("mat", "u1"),
                    ("col", "u1", 4),
                    ("uv", "<f2", 2),
                ]
            ),
        )
        out["xyz"] = p
        out["normal"] = np.rint(n[rev] * 127)
        out["mat"] = np.array([k for k, _, uv in self.attrib], "B")[rev]
        out["col"][:, :3] = np.array([c for k, c, uv in self.attrib], "B")[rev]
        out["col"][:, 3] = 255
        out["uv"] = np.array(
            [
                s
                for i, (_, _, uv) in enumerate(self.attrib)
                for s in (uv or [(0, 0)] * len(fs[i]))
            ]
        )
        indices = np.array(
            [
                j
                for f in fs
                for i in range(1, len(f) - 1)
                for j in (f[0], f[i], f[i + 1])
            ],
            "<u4",
        )
        payload = (
            struct.pack("<II", len(p), len(indices)) + out.tobytes() + indices.tobytes()
        )
        (R / (name + ".gz")).write_bytes(gzip.compress(payload, 5, mtime=0))
        (R / (name + ".hit")).write_bytes(np.array(self.hit, "<f4").tobytes())
        print(name, len(p), len(indices) // 3, len(self.hit), flush=True)


def shade(c, s):
    return tuple(max(1, min(int(i * s), 255)) for i in c)
