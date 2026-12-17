"""Regression checks for Haryeon's skeletal field model and the live battle loop."""

import json
import shutil
import struct
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))
import bloom
from spec import Invalid


class BloomTests(unittest.TestCase):
    def test_rig(self):
        glb = bloom.bake()
        n = struct.unpack_from("<I", glb, 12)[0]
        game = json.loads(glb[20 : 20 + n])
        self.assertEqual(len(game["skins"][0]["joints"]), 446)
        self.assertEqual(len(game["extras"]["haeonMotion"]["strips"]), 66)
        self.assertEqual(game["extras"]["haeonMotion"]["start"], 0)
        self.assertEqual(
            {c["name"] for c in game["animations"]},
            {
                "Ready",
                "Run",
                "Flourish",
                "Reverse",
                "Spin",
                "Gale",
                "Mist",
                "Bloom",
                "PetalVow",
            },
        )
        close = next(clip for clip in game["animations"] if clip["name"] == "PetalVow")
        joints = {game["nodes"][c["target"]["node"]]["name"] for c in close["channels"]}
        self.assertTrue(
            {"Head", "Eye1", "Lid-1", "Wrist-1", "Solstice", "Rib08"} <= joints
        )
        self.assertEqual(game["accessors"][close["samplers"][0]["input"]]["count"], 145)
        for clip in game["animations"]:
            for sampler in clip["samplers"]:
                self.assertEqual(
                    game["accessors"][sampler["input"]]["count"],
                    game["accessors"][sampler["output"]]["count"],
                )

    def test_package(self):
        if not (ROOT / "bin/web/haeon.wasm").exists():
            self.skipTest("Run rebuild-web to test the standalone build")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "game.html"
            stats = bloom.build(f)
            self.assertEqual(stats["bytes"], f.stat().st_size)
            self.assertLess(stats["bytes"], 6 * 1024**2)
            page = f.read_text(encoding="utf8")
            for k in ("FIELD", "SCRIPTS", "WASM", "GAME", "HAEON", "CSS", "HUD"):
                self.assertNotIn("@@" + k + "@@", page)
            self.assertIn("window.haeonBloom", page)


@unittest.skipUnless(shutil.which("node"), "Node required")
class CombatTests(unittest.TestCase):
    def simulate(self, *ops):
        return bloom.command(
            Namespace(action="simulate", ops=json.dumps(ops), out=None)
        )

    def test_wait_and_fail(self):
        idle = self.simulate({"frames": 1200})
        self.assertEqual(idle["hero"]["hp"], 300)
        self.assertEqual(idle["time"], 0)
        lost = self.simulate({"dx": 1}, {"frames": 2000})
        self.assertEqual(lost["end"], "lost")

    def test_boundary_and_dodge(self):
        g = self.simulate({"dz": 1, "dash": True, "frames": 110})
        self.assertLessEqual(g["hero"]["z"], 13.651)
        self.assertGreater(g["hero"]["z"], 10)

    def test_wave_and_boss(self):
        end = self.simulate(
            {"frames": 4000, "attack": True, "skill": True, "ult": True}
        )
        self.assertEqual((end["end"], end["wave"], end["kills"]), ("won", 3, 10))
        self.assertEqual(end["enemies"], [])

    def test_closeup_stops_combat(self):
        def at(n):
            return self.simulate(
                {"frames": n, "attack": True, "skill": True, "ult": True}
            )

        opening, middle, end, after = map(at, (398, 468, 542, 543))
        self.assertEqual(
            opening["cinematic"], {"name": "PetalVow", "frame": 0, "frames": 144}
        )
        self.assertEqual(middle["cinematic"]["frame"], 70)
        self.assertIsNone(end["cinematic"])
        for key in ("time", "enemies", "hero", "kills"):
            self.assertEqual(opening[key], middle[key])
            self.assertEqual(middle[key], end[key])
        self.assertEqual(after["time"], end["time"] + 1)

    def test_bad_command(self):
        with self.assertRaises(Invalid):
            self.simulate({"frames": -2})
        with self.assertRaises(Invalid):
            self.simulate({"hp": 666})
