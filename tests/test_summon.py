"""Offline checks for the animated Haryeon summon."""

from pathlib import Path
import json
import struct
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "cli"))
import summon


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


if __name__ == "__main__":
    unittest.main()
