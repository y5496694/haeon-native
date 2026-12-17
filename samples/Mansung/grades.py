# Local site reconstruction in metres. Datum = pitch. Heights inferred from the visible grades.
import math, random, gzip
import numpy as np
from pathlib import Path

R = Path("gen")


def pack(name, b):
    (R / name).write_bytes(gzip.compress(b, 6, mtime=0))


def ramp(a, b, v):
    t = np.clip((v - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def land(x, z):
    # The classroom terrace, the slope to the west of the pitch and a separate gate ramp.
    west = ramp(-45, -60, x) * ramp(130, 80, z) * ramp(-55, -4, z)
    west = np.maximum(west, ramp(-44, -60, x) * ramp(25, 56, z) * ramp(122, 94, z))
    court = 0.98 * ramp(31, 23, z)
    y = court + (4.9 - court) * west
    y += 0.35 * ramp(20, -25, z) * ramp(-8, -43, x)
    y += 1.83 * np.exp(-(((x + 61) / 8.6) ** 2) - ((z - 98) / 16.0) ** 2)
    y += 1.25 * np.exp(-(((x + 55) / 13.0) ** 2) - ((z - 37) / 10.0) ** 2)
    y += 0.72 * np.exp(-(((x - 37) / 6.0) ** 2) - ((z - 101) / 24.0) ** 2)
    y += 1.02 * np.exp(-(((x - 1) / 19.0) ** 2) - ((z - 158) / 7.0) ** 2)
    # Smooth grades under the two stairways
    for zz in [53, 89]:
        slope = np.clip((-x - 45) / 15, 0, 1) * 4.9
        blend = ramp(4.1, 2.1, abs(z - zz))
        y = y * (1 - blend) + slope * blend
    y -= ramp(157, 181, z) * 3.23
    y -= ramp(-57, -63, z) * 3.02
    y -= 3.05 * ramp(44.8, 47.5, x) * ramp(22, 5, z)
    y -= 1.83 * ramp(41, 49, x) * ramp(9, 39, z)
    y -= 2.6 * ramp(-54, -61, x) * ramp(111, 142, z)
    mask = ramp(50, 72, x) + ramp(-99, -126, x) + ramp(-66, -80, z) + ramp(174, 205, z)
    y += np.clip(mask, 0, 1) * (
        1.8 * np.sin(z * 0.059 + x * 0.13) + 3.9 * np.cos(x * 0.039) + 2.2
    )
    return y


if __name__ == "__main__":
    v = np.arange(-512, 513) * 0.5
    x, z = np.meshgrid(v, v)
    pack("relief.gz", np.rint(land(x, z) * 100).astype("<i2").tobytes())
    print(
        "west stairs, upper yard, gate",
        [
            (xx, zz, round(land(xx, zz), 2))
            for xx, zz in [(-45, 53), (-60, 53), (-2, 6), (-36, 181)]
        ],
    )
