"""Non-uniform pose curves and shot-local camera paths for Starlit (60 Hz)."""

import json
import math
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=128)
def _tangents(rows):
    # Shared velocities and accelerations at each key give C2 continuity.
    # Keep reversals local. A long hold must not borrow speed from a quick flick.
    result = []
    for i, b in enumerate(rows):
        if i == 0 or i == len(rows) - 1:
            result.append([(0.0, 0.0)] * (len(b) - 1))
            continue
        a, c = rows[i - 1], rows[i + 1]
        h, k = b[0] - a[0], c[0] - b[0]
        assert min(h, k) > 0
        values = []
        for x, y, z in zip(a[1:], b[1:], c[1:]):
            left, right = (y - x) / h, (z - y) / k
            if left * right > 0:
                v = 3 * (h + k) / ((2 * k + h) / left + (k + 2 * h) / right)
                v = math.copysign(min(abs(v), 1.85 * min(abs(left), abs(right))), v)
            else:
                v = 0
            curvature = 2.75 * (right - left) / (h + k)
            bound = 5.1 * min(abs(left) / h, abs(right) / k)
            values.append((v, max(-bound, min(bound, curvature))))
        result.append(values)
    return result


def key(t, rows):
    if t <= rows[0][0]:
        return list(rows[0][1:])
    if t >= rows[-1][0]:
        return list(rows[-1][1:])
    controls = _tangents(tuple(rows))
    i = next(i for i in range(len(rows) - 1) if t <= rows[i + 1][0])
    a, b = rows[i], rows[i + 1]
    h = b[0] - a[0]
    u = (t - a[0]) / h
    w = 1 - u
    pos = u**3 * (10 + u * (-15 + 6 * u))
    return [
        x
        + (y - x) * pos
        + h * (l * u * w**3 * (1 + 3 * u) - r * w * u**3 * (1 + 3 * w))
        + 0.5 * h * h * (p * u * u * w**3 + q * w * w * u**3)
        for x, y, (l, p), (r, q) in zip(a[1:], b[1:], controls[i], controls[i + 1])
    ]


# Camera position, target, vertical field of view and roll. Cuts have independent
# tangents. Interpolate the vertical span of the focal plane instead of zooming
# linearly while the camera moves towards the performer.
SHOTS = [
    [
        (303, 0.44, 0.29, 1.75, 0, 0.61, 0, 39, -11),
        (353, -0.36, 0.91, 1.99, 0.015, 1.10, 0.01, 39, -4),
        (417, -0.22, 1.28, 2.86, 0, 1.04, 0.022, 41, 2),
    ],
    [
        (418, 0.039, 1.652, 1.14, -0.013, 1.526, 0.033, 31, 7),
        (452, 0.086, 1.621, 0.956, -0.029, 1.548, 0.042, 30, 4),
        (474, 0.126, 1.571, 1.102, -0.043, 1.538, 0.029, 32, 0.9),
        (505, 0.132, 1.524, 1.49, -0.083, 1.47, 0.01, 35, -3.2),
        (551, 0.057, 1.449, 1.65, -0.124, 1.387, 0, 39, -5),
    ],
    [
        (552, 0.57, 1.5, 2.55, 0, 1.07, 0, 43, -10),
        (591, -0.36, 0.955, 3.22, -0.023, 1.085, 0, 41, 3),
        (613, -0.49, 0.826, 3.22, -0.002, 1.114, 0, 42, 5.4),
        (638, -0.32, 0.865, 2.91, 0.021, 1.112, 0, 44, 3.3),
        (663, -0.164, 0.966, 2.22, 0.002, 1.094, 0, 54, 1.1),
        (686, -0.101, 1.057, 1.615, -0.101, 1.057, 0, 68, 0),
        (699, -0.102, 1.13, 1.588, -0.071, 1.128, 0.006, 63, -1),
        (721, -0.099, 1.367, 1.4, 0.025, 1.347, 0.043, 49, -3),
        (738, 0.044, 1.571, 1.025, 0.111, 1.543, 0.126, 45, -3.5),
    ],
]


def write_camera(project):
    path = Path(project)
    scene = json.loads(path.read_text(encoding="utf-8"))
    track = scene["sequences"]["invitation"]
    old = track["keys"]
    keys = [p for p in old if p["time"] < 303]
    for shot in SHOTS:
        rows = []
        for frame, x, y, z, a, b, c, fov, roll in shot:
            span = math.dist((x, y, z), (a, b, c)) * math.tan(math.radians(fov) * 0.5)
            rows.append((frame, x, y, z, a, b, c, span, roll))
        last = rows[-1][0]
        ticks = set(range(rows[0][0], last, 3)) | {r[0] for r in rows}
        for tick in sorted(ticks):
            x, y, z, a, b, c, span, roll = key(tick, rows)
            fov = 2 * math.degrees(math.atan2(span, math.dist((x, y, z), (a, b, c))))
            keys.append(
                dict(
                    time=tick,
                    at=[round(i, 6) for i in (x, y, z)],
                    focus=[round(i, 6) for i in (a, b, c)],
                    fov=round(fov, 5),
                    roll=round(roll, 5),
                    curve="cut" if tick == last else "linear",
                )
            )
    track["keys"] = keys + [p for p in old if p["time"] > 738]
    path.write_text(
        json.dumps(scene, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    write_camera(Path(__file__).with_name("project.json"))
