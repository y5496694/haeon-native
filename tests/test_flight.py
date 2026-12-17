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
        self.args = SimpleNamespace(action="simulate", place=2, out=None, dusk=False)

    def test_flight_page(self):
        with tempfile.TemporaryDirectory() as d:
            page = Path(d) / "test.html"
            self.assertGreater(flight.build(page)["bytes"], 1000000)
            text = page.read_text(encoding="utf8")
            self.assertIn("haeonFlight", text)
            self.assertNotIn("__FILES__", text)
            self.assertNotIn("panoid=", text)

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
