import sys
import unittest
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cli"))
import flight
from spec import Invalid


class TestFlight(unittest.TestCase):
    def setUp(self):
        self.args = SimpleNamespace(action="simulate", place=4, out=None, dusk=False)

    def test_flight_page(self):
        with tempfile.TemporaryDirectory() as d:
            page = Path(d) / "test.html"
            self.assertGreater(flight.build(page)["bytes"], 1000000)
            text = page.read_text(encoding="utf8")
            self.assertIn("haeonFlight", text)
            self.assertNotIn("__FILES__", text)
            self.assertNotIn("panoid=", text)
            self.assertIn("requestPointerLock", text)
            self.assertIn("pointerlockchange", text)
            self.assertNotIn("village.gz", text)
            self.assertNotIn("village.hit", text)
            self.assertNotIn("광혜원 시가지", text)

    def test_terraces(self):
        import gzip
        import struct

        height = gzip.decompress((flight.ROOT / "gen" / "relief.gz").read_bytes())
        self.assertEqual(len(height), 1025 * 1025 * 2)

        def ground(x, z):
            cell = (z * 2 + 512) * 1025 + x * 2 + 512
            return struct.unpack_from("<h", height, cell * 2)[0] * 0.01

        for z in (53, 89):
            steps = [ground(x, z) for x in range(-45, -61, -1)]
            self.assertEqual(steps, sorted(steps))
            self.assertAlmostEqual(steps[-1] - steps[0], 4.9, places=2)
        self.assertGreater(ground(0, 0) - ground(0, 81), 0.9)
        self.assertGreater(ground(-36, 155) - ground(-36, 181), 2.8)

    def test_route_validation(self):
        for op in [
            {"forward": 2},
            {"frames": -1},
            {"climb": float("nan")},
            {"takeoff": 1},
            {"place": 10},
        ]:
            with self.assertRaises(Invalid):
                flight.route(1, [op])

    @unittest.skipUnless(shutil.which("node"), "Requires Node")
    def test_aircraft(self):
        def run(op):
            return flight.command(self.args, [op])["frames"][-1]

        self.assertTrue(run({"frames": 470, "forward": 1})["contact"])
        self.assertGreaterEqual(run({"frames": 210, "climb": -1})["agl"], 1.34)
        self.assertEqual(run({"frames": 90, "tour": 1}), run({"frames": 90, "tour": 1}))
        self.assertGreater(run({"frames": 120, "right": 1})["position"][0], 0)
        for n in range(1, 10):
            self.assertGreater(run({"place": n})["agl"], 1)


if __name__ == "__main__":
    unittest.main()
