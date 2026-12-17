"""Simulate the real platform game using the CLI and a recorded controller route."""

import json
import shutil
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))
import moonroad
from spec import Invalid


@unittest.skipUnless((ROOT / "bin/web/haeon.wasm").exists(), "Run rebuild-web first")
class MoonTests(unittest.TestCase):
    def test_build(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "moon.html"
            stats = moonroad.build(f)
            self.assertEqual(f.stat().st_size, stats["bytes"])
            self.assertLess(stats["bytes"], 3 * 1024**2)
            page = f.read_text(encoding="utf8")
            for tag in ("RUNTIME", "WASM", "GAME"):
                self.assertNotIn("@@" + tag + "@@", page)
            self.assertIn("window.haeonMoon", page)
            self.assertNotIn("<script src=", page)

    def run_game(self, ops, stage=1):
        if not shutil.which("node"):
            self.skipTest("Install Node to test the simulation")
        raw = ops if isinstance(ops, str) else json.dumps(ops)
        return moonroad.command(
            Namespace(action="simulate", ops=raw, out=None, stage=stage)
        )

    def test_first_frame_and_air_jump(self):
        jump = {"jump": True, "frames": 15}
        first = self.run_game([jump])
        self.assertGreater(first["at"][1], 6)
        self.assertEqual(first["air"], 1)
        quick = self.run_game([{"jump": True}, {"frames": 14}])
        self.assertLess(quick["at"][1], first["at"][1])
        double = self.run_game([jump, {}, jump])
        self.assertEqual(double["air"], 0)
        self.assertGreater(double["at"][1], 8)
        third = self.run_game([jump, {}, jump, {}, {"jump": True}])
        self.assertLess(third["vy"], 7)

    def test_dash_and_combat(self):
        dash = self.run_game([{"dash": True, "frames": 10}])
        self.assertGreater(dash["at"][0], 7)
        strike = self.run_game([{"right": True, "attack": True, "frames": 55}])
        self.assertGreaterEqual(strike["kills"], 1)
        self.assertGreaterEqual(strike["coins"], 3)
        self.assertEqual(strike["health"], 5)

    def test_end_to_end(self):
        self.assertFalse(self.run_game([], stage=3)["gateOpen"])
        final = self.run_game("@" + str(ROOT / "samples/Moonroad/route.json"))
        self.assertTrue(final["cleared"])
        self.assertTrue(final["gateOpen"])
        self.assertEqual(final["boss"], 0)
        self.assertEqual(final["flowers"], (1 << 9) - 1)
        self.assertEqual(final["index"], 2)
        self.assertGreater(final["falls"], 0)
        self.assertGreater(final["health"], 0)

    def test_bad_input(self):
        for bad in ({"fly": True}, {"dash": 1}, {"frames": 0}, {"frames": 99999}):
            with self.assertRaises(Invalid):
                self.run_game([bad])


if __name__ == "__main__":
    unittest.main()
