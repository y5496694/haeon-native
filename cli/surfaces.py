"""Seeded seamless material maps. Standard library only."""

import hashlib
import random
import struct
import zlib
from math import cos, exp, sin, sqrt, tau

from spec import check, file_hash, require

PRESETS = ("marble", "patina", "weave", "slate", "glaze")


def png(side, rgb):
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    stride = side * 3
    scan = b"".join(b"\0" + rgb[i : i + stride] for i in range(0, len(rgb), stride))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", side, side, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(scan, 6))
        + chunk(b"IEND", b"")
    )


def lattice(n, period, rng):
    # Periodic value noise. Sample at texel centers so wrap filtering sees no duplicated edge.
    grid = [rng.random() * 2 - 1 for _ in range(period * period)]
    axes = []
    for i in range(n):
        a = (i + 0.5) * period / n
        u = int(a)
        f = a - u
        axes.append((u, (u + 1) % period, f * f * (3 - 2 * f)))
    out = []
    for p, q, v in axes:
        p *= period
        q *= period
        row = [grid[p + i] * (1 - v) + grid[q + i] * v for i in range(period)]
        out.extend(row[a] + (row[b] - row[a]) * u for a, b, u in axes)
    return out


def sat(t):
    return max(0.0, min(1.0, t))


def mix(a, b, f):
    return tuple((x + (y - x) * f) for x, y in zip(a, b))


def bake(preset, n, seed):
    require(preset in PRESETS and n in (64, 128, 256, 512, 1024), "Unknown material or map size")
    rng = random.Random(seed)
    low = lattice(n, 3, rng)
    cross = lattice(n, 5, rng)
    field = [0.0] * (n * n)
    for freq, amp in ((7, 0.46), (14, 0.26), (28, 0.15), (56, 0.08), (112, 0.05), (224, 0.025)):
        if freq > n:
            break
        field = [a + b * amp for a, b in zip(field, lattice(n, freq, rng))]
    height = []
    color = bytearray()
    orm = bytearray()

    def put(dst, values):
        dst.extend(int(max(0, min(255, c)) + 0.5) for c in values)

    for k, f in enumerate(field):
        u = ((k % n) + 0.5) / n
        v = ((k // n) + 0.5) / n
        x, y = low[k], cross[k]
        grain = rng.random() - 0.5
        t = f + 0.58 * x + 0.31 * y
        if preset == "marble":
            path = abs(sin(tau * (u + 0.45 * x + 0.23 * y + 0.37 * f) + 1.35 * sin(tau * v)))
            vein = exp(-path * 13)
            haze = exp(-path * 3.6)
            gold = exp(-abs(path - 0.16) * 38) * sat(0.32 + f + x)
            base = mix((247, 240, 218), (81, 92, 98), sat(0.11 + t * 0.14 + vein * 0.6 + haze * 0.34))
            base = mix(base, (191, 132, 62), gold)
            h = 0.003 * f - 0.00045 * vein
            rough = 0.21 + 0.11 * haze
            metal = 0.76 * gold
        elif preset == "patina":
            mask = sat((t + 0.03 + grain * 0.095) * 5)
            rim = exp(-abs(t + 0.06) * 15)
            copper = mix((117, 53, 23), (244, 153, 83), sat(0.63 + x * 0.46 + grain * 0.22))
            oxide = mix((9, 48, 52), (94, 194, 158), sat(0.12 + t * 1.22 + grain * 0.28))
            base = mix(mix(copper, (72, 42, 18), rim), oxide, mask)
            h = 0.0045 * f + 0.00063 * grain + 0.0014 * mask
            rough = 0.24 + mask * 0.48 + grain * 0.14
            metal = 1 - 0.94 * mask
        elif preset == "weave":
            a, b = u * 16, v * 16
            thread = cos(tau * (a if (int(a) + int(b)) % 2 == 0 else b))
            edge = (0.5 - 0.5 * cos(tau * a)) * (0.5 - 0.5 * cos(tau * b))
            base = mix(
                (19, 34, 52),
                (87, 156, 173),
                sat(0.37 + 0.35 * edge - 0.17 * thread + 0.18 * t + grain * 0.1),
            )
            h = 0.0055 * edge - 0.001 * thread + 0.0004 * grain
            rough = 0.8 + 0.12 * f
            metal = 0
        elif preset == "glaze":
            phi = tau * (12 * u + 3 * v + 0.08 * t)
            gap = exp(-abs(sin(phi)) * 14)
            base = mix((9, 46, 79), (42, 153, 184), sat(0.4 + 0.66 * t + 0.12 * cos(phi)))
            base = mix(base, (212, 164, 67), gap)
            h = 0.0008 * f + 0.002 * cos(phi)
            rough = 0.115 + 0.13 * gap + 0.07 * f
            metal = 0.65 * gap
        else:
            seam = exp(-abs(t + 0.17) * 85)
            base = mix(
                (30, 29, 33), (105, 110, 112), sat(0.39 + f * 0.6 + 0.18 * x + 0.12 * grain + 0.16 * seam)
            )
            h = 0.0038 * f + 0.00032 * grain - 0.00067 * seam
            metal = 0.04
            rough = 0.38 + 0.26 * f
        height.append(h)
        put(color, (c + grain * 5 for c in base))
        put(orm, (255, rough * 255, metal * 255))

    normal = bytearray()
    for k, center in enumerate(height):
        i, j = k % n, k // n
        l, r = height[j * n + (i - 1) % n], height[j * n + (i + 1) % n]
        d, u = height[(k - n) % (n * n)], height[(k + n) % (n * n)]
        x, y = (l - r) * n * 0.5, (d - u) * n * 0.5
        scale = 127.5 / sqrt(1 + x * x + y * y)
        put(normal, (127.5 + scale * x, 127.5 + scale * y, 127.5 + scale))
        orm[k * 3] = round(255 * max(0.3, 1 - max(0, (l + r + d + u - 4 * center) * n * 0.37)))
    return {k: png(n, v) for k, v in (("texture", color), ("normal", normal), ("orm", orm))}


def install(root, project, name, preset, size, seed, scale, replace):
    check(name, "id")
    check(scale, "pos")
    materials = project.setdefault("materials", {})
    require(replace or name not in materials, "Material exists. Use a new ID or --replace")
    assets = project.setdefault("assets", {})
    dest = root / "assets"
    require(dest.resolve().is_relative_to(root.resolve()), "Asset directory outside project")
    dest.mkdir(exist_ok=True)
    mat = dict(color="#ffffff", roughness=1.0, metal=1.0, scale=scale)
    for slot, data in bake(preset, size, seed).items():
        digest = hashlib.sha256(data).hexdigest()
        key = "map_" + digest
        rel = "assets/" + digest + ".png"
        require(key not in assets or assets[key] == rel, "Generated asset ID conflict")
        target = root / rel
        require(target.resolve().is_relative_to(dest.resolve()), "Invalid asset path")
        if not target.exists():
            with target.open("xb") as image:
                image.write(data)
        require(file_hash(target) == digest, "Asset content mismatch")
        assets[key] = rel
        mat[slot] = key
    materials[name] = mat
    return mat
