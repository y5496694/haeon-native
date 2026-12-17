"""Retarget Haryeon's CMU takes in character space, before solving the arms."""

import json
from math import exp
from pathlib import Path

TAKES = json.loads(Path(__file__).with_name("performance.json").read_text("utf8"))


def ramp(t, a, b):
    t = max(0, min(1, (t - a) / (b - a)))
    return t * t * t * (10 + t * (6 * t - 15))


def fade(t, a, b, c, d):
    return ramp(t, a, b) * (1 - ramp(t, c, d))


def blend(v, w, k):
    return tuple(a + (b - a) * k for a, b in zip(v, w))


def sample(which, index):
    data = TAKES[which]
    f = max(0, min(data["last"] - data["first"], index - data["first"]))
    i = min(int(f), data["last"] - data["first"] - 1)
    return {
        name: blend(rows[i], rows[i + 1], f - i)
        for name, rows in data["tracks"].items()
    }


class Performance:
    def __init__(self, t):
        self.t = t
        self.entry = t < 8
        # The first camera catches the second half of the pirouette.
        # Mirror the full turn so the fan is in the hand away from the lens.
        self.sign = 1 if self.entry else -1
        self.spin = (
            fade(t, 4.55, 5.18, 6.49, 7.32)
            if self.entry
            else fade(t, 8.73, 9.31, 10.345, 10.895)
        )
        self.dance = sample(
            "spin", 681 + (t - 5.10) * 51 if self.entry else 590 + (t - 9.30) * 139
        )
        # Follow the longer release, keeping the dancer afloat through the cut.
        self.offer = fade(t, 10.485, 10.973, 11.708, 12.395)
        index = 3443 + (t - 11.27) * 112 - 42 * max(0, t - 11.515)
        self.hand = sample("offer", index)

    def pelvis(self, angles, p):
        pitch, yaw, bank = self.dance["pelvis"]
        dx, dy, dz = self.dance["travel"]
        if self.entry:
            drive = (0.54 * (pitch - 16), yaw - 360, bank * 0.67 + 5)
            travel = (0.45 * (dx + 0.13), 0.136 + 1.15 * dy, 0.22 * (dz - 0.24))
        else:
            drive = (0.67 * (pitch - 21), -yaw - 3, -0.71 * bank - 4)
            travel = (-0.68 * dx - 0.068, 0.056 + 1.31 * dy, 0.27 * (dz - 0.03))
        ax, ay, az = blend(angles, drive, self.spin * 0.945)
        x, y, z = blend(p, travel, self.spin * 0.83)
        # The reacher transfers weight onto the front foot. Here the pelvis
        # floats back as the rib cage opens, retaining the aerial silhouette.
        forward = self.hand["travel"][2]
        return (ax, ay, az), (x, y, z + self.offer * forward * 0.17)

    def spine(self, lean, turn, tilt, bow, torque, bank):
        p, q, r = self.dance["back"]
        m = self.sign
        k = self.spin
        lower = blend(
            (lean, turn, tilt),
            (0.52 * (p + 19), m * (q - 5) * 1.5, m * (r - 18) * 0.55),
            k * 0.59,
        )
        upper = blend(
            (bow, torque, bank),
            (0.36 * (p + 23), m * (q - 8), m * (r - 17) * 0.47),
            k * 0.66,
        )
        p, q, r = self.hand["back"]
        # Add the measured reach and the small counter-bank of the shoulder.
        upper = (
            upper[0] + self.offer * (p - 3.6) * 0.92,
            upper[1] + self.offer * q,
            upper[2] + self.offer * (r - 4) * 0.74,
        )
        return (*lower, *upper)

    def head(self, v):
        p, q, r = self.dance["neck"]
        m = self.sign
        # Preserve the dancer's actual spotting arc and its asymmetric recovery.
        k = self.spin * (0.57 if self.entry else 0.82)
        pose = blend(v, (p * 0.56 - 2, q * m * 0.92, r * m * 0.49), k)
        p, q, r = self.hand["neck"]
        x, y, z = pose
        tease = exp(-(((self.t - 8.195) / 0.163) ** 2))
        answer = exp(-(((self.t - 8.508) / 0.187) ** 2))
        return (
            x + (p - 12) * self.offer * 0.48 + 3.4 * tease - 1.7 * answer,
            y + (q + 12) * self.offer * 0.57 + 4.2 * tease,
            z + (r - 4) * self.offer * 0.53 - 6.4 * tease + 2.1 * answer,
        )

    def leg(self, name, v):
        side = -1 if name.endswith("-1") else 1
        prefix = "l" if side * self.sign > 0 else "r"
        pitch, bank, flexion = self.dance[prefix + "leg"]
        if name.startswith("Thigh"):
            return blend(v, (pitch, v[1], self.sign * bank), self.spin * 0.58)
        return blend(v, (flexion, v[1], v[2]), self.spin * 0.69)

    def wrist(self, side, position, pole, angle):
        # The two-bone IK in atelier has asymmetric reach, so transfer limb-
        # normalized endpoints and elbow direction rather than actor lengths.
        key = "l" if self.sign * side > 0 else "r"
        m = self.sign
        x, y, z = self.dance[key + "wrist"]
        ex, ey, ez = self.dance[key + "elbow"]
        weight = self.spin * (0.37 if side < 0 else 0.52)
        if self.entry:
            weight *= 0.49
        else:
            # Keep the hand gesture through the cut. Bring in the dancer as the fan folds.
            weight *= 0.37 + 0.63 * ramp(self.t, 9.11, 9.57)
        target = (side * 0.16 + 0.51 * m * x, 1.357 + 0.49 * y, 0.046 + 0.425 * z)
        # Leave space for the open fan and prevent the elbow pole from
        # approaching the shoulder-to-wrist axis.
        position = blend(position, target, weight)
        pole = blend(
            pole, (m * ex * 2, ey * 1.73 - 0.52, ez * 1.4 - 0.29), 0.39 * weight
        )
        if side > 0:
            x, y, z = self.hand["lwrist"]
            ex, ey, ez = self.hand["lelbow"]
            k = self.offer
            hand = (0.176 + 0.505 * x, 1.301 + 0.41 * y, 0.009 + 0.547 * z)
            position = blend(position, hand, 0.83 * k)
            pole = blend(
                pole, (0.68 + ex * 1.45, -0.74 + ey, 0.47 * ez - 0.43), 0.74 * k
            )
            angle = blend(angle, (-12 + 32 * y, -69 - 151 * x, -41 - 20 * y), k * 0.31)
        return position, pole, angle
