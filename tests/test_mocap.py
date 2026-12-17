"""Exercise the stock library with networking disabled by construction."""

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "cli"))
import haeon  # noqa: E402
import motion_glb


class CaptureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.parser = haeon.parser()[0]

    def cmd(self, *args):
        a = self.parser.parse_args(
            ["mocap", *map(str, args), "--library", str(self.base / "library")]
        )
        return haeon.dispatch(a)

    def test_agent_schema(self):
        haeon.top, haeon.table = haeon.parser()
        catalog = json.loads(haeon.dump(haeon.call(["schema", "cli"])))
        actions = catalog["commands"]["mocap"]["arguments"][0]["choices"]
        self.assertTrue({"search", "sample", "apply", "fetch"} <= set(actions))
        result = haeon.call(["mocap", "search", "점프", "--limit", "1"], stream=True)
        self.assertEqual(result["items"][0]["id"], "16_01")

    def test_offline(self):
        self.assertEqual(self.cmd("list")["total"], 7)
        self.assertEqual(self.cmd("search", "조심걷기 두리번")["items"][0]["id"], "105_18")
        self.assertEqual(self.cmd("info", "105_18")["frames"], 3363)
        self.assertEqual(self.cmd("search", "피루엣")["items"][0]["id"], "05_02")
        self.assertEqual(self.cmd("search", "팔 뻗기")["items"][0]["id"], "15_06")
        self.assertEqual(self.cmd("verify")["verified"], 7)
        self.assertEqual(self.cmd("sample", "07_01", "--start", 0.5)["frame"], 61)
        self.assertFalse(self.cmd("fetch", "09_01")["added"])
        self.assertFalse(self.cmd("info", "07_02")["installed"])
        with self.assertRaises(ValueError):
            self.cmd("fetch", "../07_01")
        with self.assertRaises(ValueError):
            self.cmd("sample", "07_01", "--start", -1)

    def test_export(self):
        out = self.base / "clip.bvh"
        self.cmd(
            "export",
            "07_01",
            "--start",
            0.1,
            "--end",
            0.6,
            "--fps",
            60,
            "--in-place",
            "--out",
            out,
        )
        text = out.read_text()
        self.assertIn("Frames: 31", text)
        self.assertEqual(text.count("JOINT "), 30)
        lines = text.split("Frame Time: ")[-1].splitlines()[1:]
        self.assertEqual(len(lines), 31)
        for row in lines:
            vals = [float(v) for v in row.split()]
            self.assertEqual(len(vals), 96)
            self.assertEqual((vals[0], vals[2]), (0, 0))
        with self.assertRaises(FileExistsError):
            self.cmd("export", "07_01", "--out", out)

    def test_rig(self):
        source = root / "samples/Haryeon"
        target = self.base / "assets" / "dancer.glb"
        self.cmd(
            "apply",
            "07_01",
            "--fps",
            60,
            "--model",
            source / "assets/dancer.glb",
            "--in-place",
            "--out",
            target,
        )
        doc, _ = motion_glb.read_model(target)
        self.assertEqual(
            [a["name"] for a in doc["animations"]], ["Starlit", "CMU_07_01"]
        )
        self.assertEqual(len(doc["animations"][1]["channels"]), 20)
        if not ((root / "bin/Haeon.exe").exists() or (root / "bin/Haeon").exists()):
            return
        project = json.loads((source / "project.json").read_text(encoding="utf8"))
        project["assets"]["dancer"] = "assets/dancer.glb"
        project["entities"]["Haryeon"]["clip"] = "CMU_07_01"
        (self.base / "project.json").write_text(json.dumps(project), encoding="utf8")
        pose = {"op": "pose", "id": "Haryeon"}
        p = subprocess.run(
            [
                sys.executable,
                str(root / "cli/haeon.py"),
                "simulate",
                str(self.base),
                "--ops",
                json.dumps([pose, {"op": "step", "frames": 25}, pose]),
            ],
            capture_output=True,
            cwd=root,
        )
        self.assertEqual(p.returncode, 0, p.stdout[:360])
        v = json.loads(p.stdout)
        self.assertFalse(v["errors"])
        first, last = (
            {j["name"]: j["world"] for j in frame["joints"]}
            for frame in (v["results"][0], v["results"][-1])
        )
        self.assertGreater(math.dist(first["Ankle1"], last["Ankle1"]), 0.06)
        self.assertGreater(math.dist(first["Wrist1"], last["Wrist1"]), 0.02)


if __name__ == "__main__":
    unittest.main()
