"""World-space secondary motion for the Haryeon rig. Distances in metres, time in seconds."""

from math import cos, sin, exp
from mathutils import Vector as V, Quaternion


def cap(d, r):
    a = d.length
    return d * (r / a) if a > r else d


def closest(p, a, b):
    axis = b - a
    return (
        a
        + max(0.0, min(1.0, (p - a).dot(axis) / max(0.0000001, axis.length_squared)))
        * axis
    )


# Frequency, air resistance, wind response, radius of contact, pose retention.
TUNING = {
    "tail": (12.0, 6.2, 1.35, 0.059, 0.53),
    "ribbon": (14.0, 7.0, 1.9, 0.019, 0.50),
    "fringe": (26.0, 12.0, 0.76, 0.006, 0.24),
    "drop": (20.0, 8.0, 0.43, 0.006, 0.49),
    "coat": (16.0, 6.9, 1.37, 0.023, 0.45),
    "skirt": (23.0, 10.0, 0.91, 0.013, 0.34),
    "sleeve": (17.0, 7.0, 1.33, 0.021, 0.5),
}


class Strip:
    """A root pin, simulated particles and a skinning palette in their parent's coordinates."""

    def __init__(self, joint, prefix, base, points, kind, seed):
        self.base = base
        self.path = list(map(V, points))
        self.names = [joint(prefix + str(i), base, p) for i, p in enumerate(self.path)]
        self.kind = kind
        self.seed = seed
        self.ds = [(p - q).length for p, q in zip(self.path, self.path[1:])]
        self.n = len(self.ds)
        assert min(self.ds) > 0.0005
        self.tip = sum(self.ds)
        self.start = None
        self.lag = self.stretch = 0.0

    def __call__(self, t, u=0):
        k = min(self.n - 0.000001, max(0, t * self.n))
        i = int(k)
        return {self.names[i]: 1 - (k - i), self.names[i + 1]: k - i}

    def step(self, t, dt, rest, obstacles):
        k, damp, gust, radius, maxLag = TUNING[self.kind]
        prev = [p.copy() for p in self.x]
        x = self.x
        x[0] = rest[0].copy()
        lengths = self.ds
        for j in range(1, self.n + 1):
            w = j / self.n
            phase = self.seed * 0.9 + 3.1 * t - 4.8 * w
            # A coherent draft, local eddies, gravity and a bending spring towards the styled contour.
            air = V(
                (
                    4.35 + 5.5 * sin(4.1 * t - 3 * w) + 2.7 * cos(phase),
                    7.3 + 5.4 * sin(5 * t + phase * 0.33 - w * 3.7),
                    4.7 * cos(phase) + 2.7 * sin(5.7 * t + w),
                )
            )
            if self.kind in ("drop", "fringe"):
                air *= 0.33
            if self.kind == "sleeve":
                air.y -= 8.0
            a = (
                air * gust
                + V((0, -9.81, 0))
                + (rest[j] - x[j]) * (k * k * (1.75 - 0.92 * w))
            )
            self.v[j] = self.v[j] * exp(-damp * dt) + a * dt
            x[j] += self.v[j] * dt
            x[j] = rest[j] + cap(x[j] - rest[j], self.tip * maxLag * w)
        # Backwards then forwards with a final root-to-tip length projection.
        for it in range(4):
            for j in range(self.n, 1, -1):
                line = x[j] - x[j - 1]
                fix = line.normalized() * (line.length - lengths[j - 1]) * 0.46
                x[j] -= fix
                x[j - 1] += fix
            for j in range(1, self.n + 1):
                p = x[j]
                for a, b, r in obstacles:
                    nearest = closest(p, a, b)
                    off = p - nearest
                    if off.length_squared < (radius + r) ** 2:
                        p = nearest + off.normalized() * (radius + r)
                axis = (rest[j] - rest[j - 1]).normalized()
                direction = (p - x[j - 1]).normalized()
                direction = axis + cap(direction - axis, maxLag * 1.55)
                # Guard against a sudden flip if a fast-moving collider passes the segment centre.
                if it == 3:
                    old = (prev[j] - prev[j - 1]).normalized()
                    direction = old + cap(
                        direction.normalized() - old,
                        dt * (9.2 if self.kind == "sleeve" else 14.0),
                    )
                x[j] = x[j - 1] + direction.normalized() * lengths[j - 1]
        for j in range(1, self.n + 1):
            self.v[j] = cap((x[j] - prev[j]) / dt, 14.0)
            self.stretch = max(
                self.stretch, abs((x[j] - x[j - 1]).length / lengths[j - 1] - 1)
            )
        self.lag = max(self.lag, (x[-1] - rest[-1]).length)

    def bake(self, t, world, solids, pose, interval, substeps=5):
        q, p = world(self.base)
        bind = [p + q @ a for a in self.path]
        target = bind
        # Raise the front guide with the thigh before projecting the cloth onto the capsules.
        # A panel spans more than its centre line. Widen the affected arc across its neighbours.
        if self.kind in ("coat", "skirt"):
            x, _, z = self.path[0]
            front = min(1.0, max(0.0, (z + 0.012) / 0.092))
            if front:
                elev = []
                for s in (-1, 1):
                    axis = q.inverted() @ world("Thigh" + str(s))[0] @ V((0, -1, 0))
                    weight = max(0.0, min(1.0, (s * x + 0.158) / 0.154))
                    elev.append(max(0.0, axis.z) * weight)
                lift = front * max(elev)
                dq = Quaternion(
                    (1, 0, 0), -lift * (1.18 if self.kind == "coat" else 1.12)
                )
                target = [bind[0] + q @ (dq @ (v - self.path[0])) for v in self.path]
        if self.start is None:
            self.start = target
            self.last = solids
            self.x = [a.copy() for a in target]
            self.v = [V() for a in target]
        for step in range(1, substeps + 1):
            u = step / substeps
            guides = [a.lerp(b, u) for a, b in zip(self.start, target)]
            contacts = [
                (a.lerp(c, u), b.lerp(d, u), r)
                for (a, b, _), (c, d, r) in zip(self.last, solids)
            ]
            self.step(t - interval * (1 - u), interval / substeps, guides, contacts)
        self.start = target
        self.last = solids
        inv = q.inverted()
        for j, name in enumerate(self.names):
            a = max(j - 1, 0)
            b = min(j + 1, self.n)
            rest = self.path[b] - self.path[a]
            bend = rest.rotation_difference(inv @ (self.x[b] - self.x[a]))
            pose(name, move=inv @ (self.x[j] - bind[j]), rotation=bend)
