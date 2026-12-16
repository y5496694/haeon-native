"""Offline mesh hierarchy. Little-endian vertex/index pages have independent offsets."""

import json
import math
import struct
import tempfile
from collections import defaultdict

from spec import require


def obj_mesh(path):
    positions, uvs, normals, vertices, faces = [], [], [], [], []
    ids = {}

    def attr(table, i):
        if i == "":
            return None
        n = int(i)
        require(n != 0 and -len(table) <= n <= len(table), "OBJ index out of range")
        return table[n - 1 if n > 0 else n]

    for line in path.open(encoding="utf-8-sig"):
        row = line.partition("#")[0].split()
        if not row:
            continue
        key = row[0]
        if key in ("v", "vt", "vn"):
            arr = {"v": positions, "vt": uvs, "vn": normals}[key]
            size = 2 if key == "vt" else 3
            data = tuple(float(x) for x in row[1 : size + 1])
            require(
                len(data) == size and all(math.isfinite(x) and abs(x) < 1e9 for x in data),
                "Bad OBJ coordinate",
            )
            arr.append(data)
        if key != "f":
            continue
        face = []
        for token in row[1:]:
            a, b, c = (token.split("/") + ["", ""])[:3]
            point = attr(positions, a)
            require(point is not None, "Missing face position")
            tex = attr(uvs, b) or (0, 0)
            normal = attr(normals, c) or (0, 0, 0)
            vertex = point + normal + (tex[0], 1 - tex[1])
            if vertex not in ids:
                ids[vertex] = len(vertices)
                vertices.append(vertex)
            face.append(ids[vertex])
        for j in range(2, len(face)):
            tri = face[0], face[j - 1], face[j]
            if len(set(tri)) == 3:
                faces.append(tri)
    require(faces, "Empty OBJ")
    smooth = [[0.0, 0.0, 0.0] for _ in vertices]
    for tri in faces:
        p, q, r = (vertices[i] for i in tri)
        u = [b - a for a, b in zip(p, q)]
        v = [b - a for a, b in zip(p, r)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        for i in tri:
            for k in range(3):
                smooth[i][k] += n[k]
    for i, v in enumerate(vertices):
        n = v[3:6] if any(v[3:6]) else smooth[i]
        length = math.hypot(*n)
        if length:
            vertices[i] = v[:3] + tuple(x / length for x in n) + v[6:]
    return vertices, faces


def build(source, out, leaf):
    require(
        source.suffix.lower() == ".obj" and out.suffix.lower() == ".hvg", "Use OBJ input and .hvg output"
    )
    require(not out.exists() and 64 <= leaf <= 2048, "Choose a new path and leaf budget 64..2048")
    vertices, faces = obj_mesh(source)
    nodes = []

    def point(i):
        return vertices[i][:3]

    def centroid(tri, k):
        return sum(vertices[i][k] for i in tri) / 3

    # Preserve every cut edge. Adjacent clusters at different depths share exactly the same boundary.
    def simplify(tris, low, step):
        edges = defaultdict(int)
        for a, b, c in tris:
            for i, j in ((a, b), (b, c), (c, a)):
                edges[min(i, j), max(i, j)] += 1
        border = {i for edge, count in edges.items() if count != 2 for i in edge}
        bins = {}
        mapping = {}
        max_error = 0.0
        for i in sorted({i for tri in tris for i in tri}):
            if i in border:
                mapping[i] = i
                continue
            key = tuple(int((x - base) / step) for x, base in zip(point(i), low))
            mapped = bins.setdefault(key, i)
            mapping[i] = mapped
            max_error = max(max_error, math.dist(point(i), point(mapped)))
        reduced = {}
        for tri in tris:
            q = tuple(mapping[i] for i in tri)
            if len(set(q)) == 3:
                reduced[tuple(sorted(q))] = q
        return list(reduced.values()), max_error

    def visit(tris, depth):
        idx = len(nodes)
        nodes.append(None)
        points = {i for tri in tris for i in tri}
        low = [min(vertices[i][j] for i in points) for j in range(3)]
        high = [max(vertices[i][j] for i in points) for j in range(3)]
        mid = [(x + y) * 0.5 for x, y in zip(low, high)]
        radius = math.dist(low, high) * 0.5
        children = []
        err = 0.0
        proxy = tris
        if len(tris) > leaf:
            axis = max(range(3), key=lambda i: high[i] - low[i])
            sorted_tris = sorted(tris, key=lambda q: centroid(q, axis))
            h = len(tris) // 2
            children = [visit(sorted_tris[:h], depth + 1), visit(sorted_tris[h:], depth + 1)]
            for n in [12, 7, 4, 2]:
                trial, error = simplify(tris, low, max(1e-8, 2 * radius / n))
                if trial and len(trial) < len(proxy):
                    proxy, err = trial, error
                if len(proxy) <= leaf:
                    break
            err = max(err, radius * 0.018, max(nodes[k]["error"] for k in children))
        require(len(proxy) <= 65536, "Mesh has too many open edges. Weld seams or split the source.")
        lut = {}
        indices = [lut.setdefault(i, len(lut)) for t in proxy for i in t]
        start = body.tell()
        for i in lut:
            body.write(struct.pack("<8f", *vertices[i]))
        body.write(struct.pack("<%dI" % len(indices), *indices))
        nodes[idx] = dict(
            at=start,
            vertices=len(lut),
            indices=len(indices),
            center=mid,
            radius=radius,
            error=err,
            children=children,
        )
        return idx

    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=out.parent) as body:
        visit(faces, 0)
        header = json.dumps(dict(nodes=nodes, triangles=len(faces)), separators=(",", ":")).encode()
        require(len(header) <= 32 * 1024 * 1024, "Too many pages")
        body.seek(0)
        with out.open("xb") as f:
            f.write(struct.pack("<4sI", b"HVG1", len(header)))
            f.write(header)
            while chunk := body.read(1048576):
                f.write(chunk)
    return dict(
        path=str(out),
        pages=len(nodes),
        triangles=len(faces),
        coarse=nodes[0]["indices"] // 3,
        bytes=out.stat().st_size,
    )
