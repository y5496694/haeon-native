"""Offline checks for the animated Haryeon summon."""

import json
import struct
import subprocess
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "cli"))
import summon  # noqa: E402


class HaryeonTests(unittest.TestCase):
    def setUp(self):
        self.project = json.loads(
            (summon.ROOT / "project.json").read_text(encoding="utf8")
        )

    def test_animation(self):
        with open(summon.ROOT / self.project["assets"]["dancer"], "rb") as f:
            signature, version, size, n, tag = struct.unpack("<4sIII4s", f.read(20))
            self.assertEqual((signature, version, tag), (b"glTF", 2, b"JSON"))
            g = json.loads(f.read(n))
        bones = {g["nodes"][j]["name"] for j in g["skins"][0]["joints"]}
        self.assertTrue(
            {
                "Head",
                "Finger1.1",
                "Silk3",
                "Eye1",
                "Smile",
                "Solstice",
                "Arm-1",
            }.issubset(bones)
        )
        self.assertEqual(sum(n.startswith("Rib") for n in bones), 16)
        self.assertEqual(sum(n.startswith(("Finger", "Thumb")) for n in bones), 30)
        self.assertTrue(
            {"Thumb-1.2", "Elbow1", "Wrist-1", "Wave5.7", "Solstice"}.issubset(bones)
        )
        self.assertEqual(
            size, (summon.ROOT / self.project["assets"]["dancer"]).stat().st_size
        )
        self.assertEqual(
            g["animations"][0]["name"], self.project["entities"]["Haryeon"]["clip"]
        )
        self.assertTrue(
            all(
                "JOINTS_0" in x["attributes"] and "WEIGHTS_0" in x["attributes"]
                for x in g["meshes"][0]["primitives"]
            )
        )
        self.assertEqual(len(g["images"]), 2)

    def test_inspection_camera(self):
        import math
        from argparse import Namespace

        def camera(**args):
            opts = dict(
                action="capture",
                model=False,
                face=False,
                hand=None,
                angle=0,
                elevation=None,
                distance=None,
            )
            return summon.orbit_camera(Namespace(**(opts | args)))

        self.assertIsNone(camera())
        self.assertEqual(camera(face=True)["d"], 1.03)
        self.assertEqual(camera(hand="open")["focus"], "open")
        self.assertEqual(camera(elevation=0)["b"], 0)
        view = camera(face=True, angle=-2, elevation=-12, distance=0.996)
        self.assertEqual(view["focus"], "face")
        self.assertAlmostEqual(view["a"], math.radians(-2))
        self.assertAlmostEqual(view["b"], math.radians(-12))
        self.assertEqual(view["d"], 0.996)
        for invalid in (
            dict(elevation=90),
            dict(distance=0),
            dict(elevation=float("nan")),
            dict(distance=float("inf")),
            dict(distance=1, action="render"),
        ):
            with self.assertRaises(summon.Invalid):
                camera(**invalid)

    def test_motion_curves_and_cuts(self):
        import tempfile

        motion = summon.module("motion")
        for shot in motion.SHOTS:
            for point in shot:
                self.assertEqual(
                    [round(n, 6) for n in motion.key(point[0], shot)], list(point[1:])
                )
        points = [(0, 0.2), (0.1, 0.7), (0.73, 1.1), (1.4, -0.31), (5.6, -0.31)]

        def v(t):
            return motion.key(t, points)[0]

        h = 0.00001
        for t, value in points[1:-1]:
            self.assertAlmostEqual(v(t), value, places=8)
            left = (3 * v(t) - 4 * v(t - h) + v(t - 2 * h)) / (2 * h)
            right = (-3 * v(t) + 4 * v(t + h) - v(t + 2 * h)) / (2 * h)
            self.assertAlmostEqual(left, right, places=5)

            def accel(s):
                return (
                    2 * v(t) - 5 * v(t + s) + 4 * v(t + 2 * s) - v(t + 3 * s)
                ) / s**2

            self.assertLess(abs(accel(h) - accel(-h)), 0.002)
        self.assertAlmostEqual(v(2), -0.31)
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "project.json"
            config.write_text(json.dumps(self.project), encoding="utf8")
            motion.write_camera(config)
            self.assertEqual(
                json.loads(config.read_text(encoding="utf8")), self.project
            )
        keys = self.project["sequences"]["invitation"]["keys"]
        self.assertEqual(
            [k["time"] for k in keys if k["curve"] == "cut"], [149, 302, 417, 551, 738]
        )

    def test_capture_timing(self):
        actor = summon.module("acting")
        for key, clip, start, end in [
            ("spin", "05_02", 500, 829),
            ("offer", "15_06", 3354, 3541),
        ]:
            take = actor.TAKES[key]
            self.assertEqual(
                (take["clip"], take["first"], take["last"], take["hz"]),
                (clip, start, end, 120),
            )
            for track in take["tracks"].values():
                self.assertEqual(len(track), end - start + 1)
        # The mirrored turn preserves the performer's head turn and weight transfer.
        yaw = [
            actor.Performance(t).pelvis((0, 0, 0), (0, 0, 0))[0][1]
            for t in (9.36, 9.90, 10.32)
        ]
        self.assertGreater(yaw[0] - yaw[1], 120)
        self.assertGreater(yaw[1] - yaw[2], 100)
        angles = [actor.Performance(t).head((0, 0, 0))[1] for t in (9.66, 10.15)]
        self.assertGreater(angles[0] - angles[1], 55)
        # The captured wrist, not a static wrist target, drives extension.
        hand = [
            actor.Performance(t).wrist(1, (0.1, 1.22, 0.33), (0, -1, 0), (0, 0, 0))[0]
            for t in (10.92, 11.42)
        ]
        self.assertGreater(hand[1][2] - hand[0][2], 0.12)
        self.assertGreater(hand[1][1] - hand[0][1], 0.12)

    def test_cue_times(self):
        seq = self.project["sequences"]["invitation"]
        self.assertEqual(seq["length"], 1050)
        for track in ("keys", "events"):
            times = [k["time"] for k in seq[track]]
            self.assertEqual(times, sorted(set(times)))
            self.assertLessEqual(max(times), seq["length"])
        self.assertEqual([c["event"] for c in seq["events"]][-1], "award")
        self.assertTrue(all(c["event"] in self.project["rules"] for c in seq["events"]))

    @unittest.skipUnless(
        (root / "bin/Haeon.exe").exists() or (root / "bin/Haeon").exists(),
        "Build Haeon to test native secondary motion",
    )
    def test_gust_at_fixed_pose(self):
        import math

        def simulate(ops):
            proc = subprocess.run(
                [
                    sys.executable,
                    str(root / "cli/haeon.py"),
                    "simulate",
                    str(summon.ROOT),
                    "--ops",
                    json.dumps(ops),
                ],
                cwd=root,
                check=True,
                capture_output=True,
            )
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertFalse(data["errors"])
            return data["results"]

        ops = json.loads((summon.ROOT / "wind.json").read_text(encoding="utf8"))
        pose = ops[1]
        before, gust, after, settled, disabled, base, _, again = simulate(
            ops
            + [{"op": "wind", "id": "Haryeon", "gust": [12, 0, 0], "advance": 12}, pose]
        )
        self.assertEqual(before["elapsed"], after["elapsed"])
        self.assertEqual(gust["chains"], 66)
        self.assertEqual(gust["links"], 356)
        # Contact is reported per tick. A lock can have separated again by tick 12.
        _, *burst = simulate(
            [ops[0], pose, dict(ops[2], advance=1)]
            + [{"op": "wind", "id": "Haryeon", "advance": 1}] * 11
            + [pose]
        )
        self.assertEqual(burst[-1]["joints"], after["joints"])
        self.assertGreater(sum(frame["contactCorrections"] for frame in burst[:-1]), 0)
        self.assertTrue(all(frame["maxStretch"] < 1e-5 for frame in burst[:-1]))
        self.assertEqual(disabled["contactCorrections"], 0)
        self.assertLess(gust["maxStretch"], 1e-5)
        self.assertLess(settled["maxStretch"], 1e-5)
        self.assertEqual(settled["steps"] - gust["steps"], 270)
        self.assertLess(settled["maxOffset"], gust["maxOffset"])
        self.assertFalse(disabled["enabled"])
        self.assertEqual(base["joints"], again["joints"])

        def coords(frame):
            return {j["name"]: j["world"] for j in frame["joints"]}

        p, q = coords(before), coords(after)
        for name in ("Head", "Wrist1", "Silk0", "Fringe7.0", "Sleeve1.0", "Hem3.0"):
            self.assertEqual(p[name], q[name], name)
        for name in (
            "Silk7",
            "Fringe7.5",
            "Sleeve1.5",
            "SleeveFront1.5",
            "SleeveBack1.5",
            "SleeveFront-1.6",
            "SleeveBack-1.6",
            "Hem3.4",
            "Pleat1.2",
            "Knot1.4",
        ):
            self.assertGreater(math.dist(p[name], q[name]), 0.0001, name)

        # Missing draw calls must not change the fixed-rate trajectory.
        middle, last = simulate(
            [{"op": "step", "frames": 444}, pose, {"op": "step", "frames": 242}, pose]
        )
        self.assertEqual(middle["elapsed"], 444)
        self.assertEqual(before["joints"], last["joints"])

    def test_animation_and_dynamic_joints(self):
        """Check actual animation data including key continuity and separate runtime strips."""
        import math

        path = summon.ROOT / self.project["assets"]["dancer"]
        data = path.read_bytes()
        chunk_size = struct.unpack_from("<I", data, 12)[0]
        g = json.loads(data[20 : 20 + chunk_size])
        clip = g["animations"][0]
        tracks = {
            (g["nodes"][c["target"]["node"]]["name"], c["target"]["path"]): clip[
                "samplers"
            ][c["sampler"]]
            for c in clip["channels"]
        }

        def samples(idx):
            a = g["accessors"][idx]
            v = g["bufferViews"][a["bufferView"]]
            start = 28 + chunk_size + v.get("byteOffset", 0) + a.get("byteOffset", 0)
            self.assertEqual(a["componentType"], 5126)
            size = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
            return list(
                struct.iter_unpack(
                    f"<{size}f", data[start : start + size * 4 * a["count"]]
                )
            )

        def channel(name, kind="rotation"):
            tr = tracks[name, kind]
            t = [x[0] for x in samples(tr["input"])]
            p = samples(tr["output"])
            self.assertEqual(len(t), len(p))
            self.assertTrue(all(math.isfinite(x) for v in p for x in v))
            self.assertAlmostEqual(t[-1] - t[0], 17.5, places=3)
            self.assertTrue(
                all(0 < b - a < 0.017 for a, b in zip(t, t[1:]) if 5 < a < 12.25)
            )
            return [v for k, v in zip(t, p) if 5 < k < 12.25]

        parents = {
            g["nodes"][child]["name"]: node["name"]
            for node in g["nodes"]
            for child in node.get("children", [])
        }
        self.assertEqual(parents["Thorax"], "Spine")
        for name in ("Clavicle-1", "Clavicle1", "Neck"):
            self.assertEqual(parents[name], "Thorax")
        self.assertNotEqual(channel("Spine"), channel("Thorax"))

        # Compare actual animated displacements with the first (closed) pose.
        def openness(side):
            positions = channel("Lid" + side, "translation")
            distances = [math.dist(positions[0], p) for p in positions]
            travel = max(distances)
            self.assertGreater(travel, 0.01)
            return [d / travel for d in distances]

        a, b = openness("1"), openness("-1")
        # Except for the intentional wink, opening is binocular.
        self.assertLess(
            max(
                abs(x - y)
                for tick, (x, y) in enumerate(zip(a, b), 301)
                if not 482 <= tick <= 508
            ),
            0.05,
        )
        for tick in range(490, 496):
            self.assertGreater(a[tick - 301], 0.80)
            self.assertLess(b[tick - 301], 0.025)
        for values in (a, b):

            def at(seconds):
                return values[round(60 * seconds) - 301]

            self.assertLess(at(7.33), 0.01)
            self.assertTrue(0.31 < at(7.45) < 0.79)
            self.assertGreater(at(7.62), 0.95)
            self.assertGreater(at(8.88), 0.91)
            self.assertGreater(at(9.1), 0.93)
            self.assertGreater(min(values[round(10.6 * 60) - 301 :]), 0.77)
        for name in (
            "Eye1",
            "Eye-1",
            "Lid1",
            "Under-1",
            "Jaw",
            "Brow1",
            "Smile",
            "Cheek-1",
        ):
            p = channel(name, "translation")
            self.assertGreater(max(math.dist(p[0], v) for v in p), 0.002, name)
        for s in (-1, 1):
            for n in (
                f"Finger{s}.1.PIP",
                f"Finger{s}.1",
                f"Clavicle{s}",
                f"Wrist{s}",
                f"Elbow{s}",
            ):
                values = channel(n)
                self.assertGreater(
                    max(math.dist(values[0], v) for v in values), 0.005, n
                )
                turns = [
                    2 * math.acos(min(1.0, abs(sum(x * y for x, y in zip(a, b)))))
                    for a, b in zip(values, values[1:])
                ]
                # Full extension must ease in, including the salute at 11.32s.
                arm = n.startswith(("Elbow", "Wrist"))
                self.assertLess(max(turns), math.radians(5 if arm else 16), n)
                if arm:
                    change = max(abs(b - a) for a, b in zip(turns, turns[1:]))
                    self.assertLess(change, math.radians(1.0), n)
        thumb = channel("Thumb1.1")
        self.assertGreater(max(math.dist(thumb[0], v) for v in thumb), 0.005)
        self.assertNotEqual(channel("Finger1.2.DIP"), channel("Finger1.0.DIP"))
        rig = g["extras"]["haeonMotion"]
        strips = rig["strips"]
        simulated = [name for strip in strips for name in strip["nodes"]]
        self.assertEqual(len(set(simulated)), len(simulated))
        self.assertEqual(len(strips), 66)
        self.assertEqual(len(simulated), 360)
        self.assertEqual(len(rig["capsules"]), 10)
        self.assertEqual(len(rig["links"]), 356)
        kinds = {name: strip["kind"] for strip in strips for name in strip["nodes"]}
        counts = {}
        pairs = set()
        for link in rig["links"]:
            a, b = link["a"], link["b"]
            self.assertNotEqual(a, b)
            self.assertEqual(kinds[a], kinds[b])
            pair = frozenset((a, b))
            self.assertNotIn(pair, pairs)
            pairs.add(pair)
            kind = kinds[a]
            counts[kind] = counts.get(kind, 0) + 1
            self.assertTrue(0 < link["stiffness"] <= 1)
            if kind == "tail":
                self.assertTrue(0 < link["clearance"] <= 0.11)
            else:
                self.assertTrue(0 <= link["slack"] < 1)
        self.assertEqual(counts, {"sleeve": 96, "skirt": 20, "tail": 240})
        self.assertTrue(set(simulated).isdisjoint({k for k, path in tracks}))
        self.assertTrue(
            {
                "Fringe7.5",
                "Silk7",
                "Wave2.6",
                "Sleeve-1.5",
                "Hem3.4",
                "Pleat1.2",
                "Knot1.4",
            }
            <= set(simulated)
        )
        bones = {g["nodes"][j]["name"] for j in g["skins"][0]["joints"]}
        self.assertTrue(set(simulated) <= bones)
        self.assertTrue(all(o[k] in bones for o in rig["capsules"] for k in ("a", "b")))
        for strip in strips:
            self.assertTrue(
                all(0 <= i < len(rig["capsules"]) for i in strip["contact"])
            )
            self.assertEqual(len(strip["tuning"]), 5)
            self.assertTrue(all(math.isfinite(v) and v > 0 for v in strip["tuning"]))
            self.assertTrue(2 <= len(strip["nodes"]) <= 64)
            if strip["kind"] in ("skirt", "coat"):
                self.assertTrue(strip["cloth"])
                self.assertEqual(strip["lift"][:2], ["Thigh-1", "Thigh1"])


if __name__ == "__main__":
    unittest.main()
