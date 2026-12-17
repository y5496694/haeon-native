"""Offline checks for the animated Haryeon summon."""

from pathlib import Path
import json
import struct
import sys
import unittest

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

    def test_cue_times(self):
        seq = self.project["sequences"]["invitation"]
        self.assertEqual(seq["length"], 1050)
        for track in ("keys", "events"):
            times = [k["time"] for k in seq[track]]
            self.assertEqual(times, sorted(set(times)))
            self.assertLessEqual(max(times), seq["length"])
        self.assertEqual([c["event"] for c in seq["events"]][-1], "award")
        self.assertTrue(all(c["event"] in self.project["rules"] for c in seq["events"]))

    def test_baked_channels(self):
        """Check actual animation data including subframe continuity and independent follow-through."""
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

        for name in (
            "Lid1",
            "Under-1",
            "Jaw",
            "Brow1",
            "Smile",
            "Cheek-1",
            "Silk7",
            "Wave2.6",
            "Sleeve-1.5",
            "Hem3.4",
            "Pleat1.2",
            "Knot1.4",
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
                f"Sleeve{s}.5",
            ):
                values = channel(n)
                self.assertGreater(
                    max(math.dist(values[0], v) for v in values), 0.005, n
                )
                turns = [
                    2 * math.acos(min(1.0, abs(sum(x * y for x, y in zip(a, b)))))
                    for a, b in zip(values, values[1:])
                ]
                self.assertLess(max(turns), math.radians(16), n)
        thumb = channel("Thumb1.1")
        self.assertGreater(max(math.dist(thumb[0], v) for v in thumb), 0.005)
        self.assertNotEqual(channel("Finger1.2.DIP"), channel("Finger1.0.DIP"))
        self.assertNotEqual(
            channel("Wave2.4", "translation"), channel("Wave3.4", "translation")
        )


if __name__ == "__main__":
    unittest.main()
