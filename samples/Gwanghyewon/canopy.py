# Sample a layered procedural canopy into a crossed-card atlas.
import numpy as np, cv2, math, random
from pathlib import Path

rng = random.Random(927)
rn = rng.uniform
size = 512
atlas = np.zeros((size, size * 4, 4), "uint8")
for k in range(4):
    canvas = np.zeros((size, size, 4), "uint8")

    def limb(p, q, w):
        cv2.line(
            canvas,
            tuple(np.int32(p)),
            tuple(np.int32(q)),
            (35, 44, 51, 255),
            max(1, int(w)),
            cv2.LINE_AA,
        )

    base = (249, 512)
    limb(base, (253, 175), 11)
    clusters = []
    for j in range(111):
        a = rn(0, math.tau)
        b = rn(-1, 1)
        h = 200 + 164 * b
        v = rn(0.45, 1) * math.sqrt(1 - b * b)
        x = 250 + 184 * v * math.cos(a)
        z = 185 * v * math.sin(a)
        if k == 1:
            x = 250 + (x - 250) * (0.7 + 0.24 * b)
            h = 212 + 168 * b
        if k == 3:
            h = 205 + 120 * b
        r = rn(15, 37)
        mid = (250 + (x - 250) * 0.45, h + rn(20, 63))
        limb((252, min(450, h + 157)), mid, 3.5)
        limb(mid, (x, h), 1.6)
        clusters.append((z, x, h, r))
    for z, x, y, r in sorted(clusters):
        lit = (
            0.68
            + 0.28 * max(-1, min(1, (200 - y) * 0.006 + (x - 250) * 0.002 + z * 0.002))
        ) * rn(0.8, 1.24)
        for a in range(250):
            ang = rn(0, math.tau)
            rad = math.sqrt(rn(0.02, 1))
            u = rad * math.cos(ang)
            v = rad * math.sin(ang)
            px = int(x + r * u)
            py = int(y + r * v * 0.92)
            if rng.random() < 0.06:
                py += 7
            shade = (
                lit
                * (
                    0.69
                    + 0.52
                    * max(-0.32, 0.42 * u - 0.77 * v + 0.45 * math.sqrt(1 - rad**2))
                )
                * rn(0.61, 1.29)
            )
            c = [
                min(240, int(i * shade))
                for i in [
                    (111, 142, 61),
                    (78, 109, 53),
                    (131, 151, 59),
                    (105, 142, 68),
                ][k]
            ]
            cv2.ellipse(
                canvas,
                (px, py),
                (rng.randint(1, 3), rng.randint(2, 4)),
                rn(0, 180),
                0,
                360,
                (*c[::-1], 255),
                -1,
                cv2.LINE_AA,
            )
    atlas[:, k * 512 : (k + 1) * 512] = canvas
cv2.imwrite("gen/canopy.png", atlas)
