"""End-to-end tests against the bundled runtime. Uses only the standard library."""

import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOME = Path(__file__).resolve().parents[1]
CLI = [sys.executable, "-B", str(HOME / "cli/haeon.py")]


def triangle(path):
    """Embedded triangle + one second translation animation, glTF 2.0."""
    payload = struct.pack("<17f", 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0)
    doc = {
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": len(payload)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": a, "byteLength": b} for a, b in [(0, 36), (36, 8), (44, 24)]
        ],
        "accessors": [
            dict(bufferView=0, componentType=5126, count=3, type="VEC3", min=[0, 0, 0], max=[1, 1, 0]),
            dict(bufferView=1, componentType=5126, count=2, type="SCALAR", min=[0], max=[1]),
            dict(bufferView=2, componentType=5126, count=2, type="VEC3"),
        ],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "animations": [
            {
                "name": "Rise",
                "channels": [{"sampler": 0, "target": {"node": 0, "path": "translation"}}],
                "samplers": [{"input": 1, "output": 2}],
            }
        ],
        "nodes": [{"mesh": 0, "name": "TestMesh"}],
        "scenes": [{"nodes": [0]}],
        "scene": 0,
    }
    meta = json.dumps(doc).encode()
    meta += b" " * (-len(meta) % 4)
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(payload), len(meta), b"JSON")
        + meta
        + struct.pack("<I4s", len(payload), b"BIN\0")
        + payload
    )


class Engine(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get("HAEON_TEST_DIR", HOME / "_tests"))
        scratch.mkdir(exist_ok=True, parents=True)
        td = tempfile.TemporaryDirectory(dir=scratch, ignore_cleanup_errors=True)
        self.addCleanup(td.cleanup)
        self.base = Path(td.name).resolve()
        self.root = self.base / "테스트 game"
        self.rev = self.cli("init")["revision"]

    def cli(self, cmd, *args, doc=None, fail=False):
        argv = [*CLI, cmd, str(self.root), *map(str, args)]
        res = subprocess.run(
            argv,
            input=json.dumps(doc) if doc is not None else "",
            encoding="utf-8",
            capture_output=True,
            timeout=50,
        )
        self.assertTrue(res.stdout, res.stderr)
        out = json.loads(res.stdout)
        self.assertEqual(out["ok"], not fail, out)
        self.assertEqual(res.returncode, 2 if fail else 0, out)
        return out

    def template(self, name):
        self.root = self.base / name
        self.cli("init", "--template", name)

    def media(self, *ops, fail=False, extra=()):
        return self.cli("simulate", *extra, "--ops", "-", doc=ops, fail=fail)

    def test_afterglow_contract(self):
        self.root = HOME / "examples" / "Afterglow"
        route = json.loads((self.root / "route.json").read_text(encoding="utf8"))
        save = self.base / "midway.json"
        halfway = len(route) // 2
        first = self.media(*route[:halfway], extra=("--save", save))
        self.assertTrue(first["snapshot"]["state"]["motorOn"])
        restored = self.media(*route[halfway:], extra=("--load", save))["snapshot"]
        clean = self.media(*route)["snapshot"]
        self.assertEqual(clean["state"]["stage"], 5)
        self.assertEqual(restored["state"], clean["state"])
        self.assertGreater(clean["state"]["payout"], 0)
        self.assertFalse(clean["state"]["motorOn"])

    def test_sprite_quests(self):
        for template in ("glade", "harbor"):
            self.template(template)
            report = self.cli("simulate", "--ops", "@" + str(self.root / "route.json"))
            self.assertTrue(report["snapshot"]["won"])
            self.assertEqual(report["snapshot"]["state"]["gems"], 3)

    def test_tile_edits_persist(self):
        self.template("glade")
        dst = self.base / "save.json"
        grid = self.media(
            dict(op="actor2d", actor="spark0", visible=False, at=[8, 2]),
            dict(op="tile2d", col=11, row=16, tile="."),
            extra=("--save", dst),
        )
        report = self.media(dict(op="step", frames=108, move=[1, 0]), extra=("--load", dst))
        for field in ("actors", "tiles"):
            self.assertEqual(grid["snapshot"]["plane"][field], report["snapshot"]["plane"][field])
        self.assertFalse(report["snapshot"]["plane"]["flip"])
        self.assertGreater(report["snapshot"]["at"][0], 12)
        self.assertEqual(report["snapshot"]["state"]["gems"], 0)
        self.media(dict(op="tile2d", col=999, row=0, tile="."), fail=True)
        self.media(dict(op="actor2d", actor="spark0", sprite="missing"), fail=True)

    def test_sprite_surface(self):
        self.template("harbor")
        dest = self.base / "pixel.png"
        out = self.cli("capture", "--driver", "warp", "--size", "480x270", "--out", dest)
        self.assertEqual(out["metrics"]["renderer"], "Haeon sprites")
        self.assertGreater(dest.stat().st_size, 2000)
        self.cli("patch", "-", doc=[dict(op="replace", path="/plane/map/0", value="X")], fail=True)

    def test_cinematic_cut_restore_and_seek(self):
        self.template("pulse")
        dst = self.base / "camera.json"
        s = self.media(dict(op="step", frames=55), extra=("--save", dst))
        self.assertEqual(s["view"]["time"], 55)
        self.assertLess(s["view"]["eye"][0], 0)
        resumed = self.media(dict(op="step"), extra=("--load", dst))
        self.assertGreater(resumed["view"]["eye"][0], 6)
        self.assertEqual(resumed["view"], self.media(dict(op="step", frames=56))["view"])
        jumped = self.media(dict(op="sequence", name="opening", time=127, silent=True))
        self.assertFalse(any(e["rule"] == "signal" for e in jumped["events"]))
        self.assertEqual(self.media(dict(op="step", frames=217))["view"]["sequence"], "")
        self.assertEqual(self.media(dict(op="step", use=True))["view"]["sequence"], "")
        self.media(dict(op="sequence", name="opening", time=9999), fail=True)
        self.cli(
            "patch",
            "-",
            doc=[dict(op="replace", path="/sequences/opening/keys/0/time", value=31)],
            fail=True,
        )

    def test_optical_score_and_timeout(self):
        self.template("pulse")
        route = json.loads((self.root / "route.json").read_text(encoding="utf8"))
        result = self.media(*route, dict(op="step", frames=3700))
        self.assertEqual(result["snapshot"]["state"]["score"], 500)
        self.assertTrue(result["snapshot"]["won"])
        self.assertEqual(result["snapshot"]["state"]["seconds"], 0)

    def test_blender_manifest_and_toon(self):
        self.template("pulse")
        manifest = self.root / "art/blender.json"
        self.assertTrue((manifest.parent / "Pulse.blend").is_file())
        manifest.write_text(json.dumps(dict(item=dict(source="../scene.blend"))))
        self.cli("blender", fail=True)
        self.cli("patch", "@" + str(HOME / "examples/toon-dusk.patch.json"))
        report = self.cli(
            "capture", "--size", "384x216", "--driver", "warp", "--out", self.base / "ink.png"
        )
        self.assertTrue(report["metrics"]["toonOutline"])

    def test_drift_path_and_recovery(self):
        self.template("marea")

        def run(side, frames, steer, actions):
            ops = [dict(op="step", frames=frames, move=[0, 1]), dict(op="state")]
            for ticks, turn, drift in actions:
                ops.append(dict(op="step", frames=ticks, move=[side * steer * turn, 1], jump=drift))
                ops.append(dict(op="state"))
            snapshots = [r["snapshot"] for r in self.media(*ops)["results"]]
            start = snapshots[0]
            h = start["state"]["heading"]

            def right(vec):
                return side * (math.cos(h) * vec[0] + math.sin(h) * vec[2])

            for row in snapshots[1:]:
                self.assertEqual(row["state"]["hits"], 0)
            return [
                (right(row["velocity"]), right(row["at"]) - right(start["at"]), row["state"])
                for row in snapshots[1:]
            ]

        for side in (-1, 1):
            for frames, steer in [(350, 1), (422, 0.65)]:
                with self.subTest(side=side, frames=frames):
                    first, mid, apex, release, settled = run(
                        side,
                        frames,
                        steer,
                        [(1, 1, True), (9, 1, True), (5, 1, True), (1, 0, False), (24, 0, False)],
                    )
                    # Measure actual velocity and displacement in the original road frame.
                    self.assertGreater(first[0], 0)
                    self.assertGreater(mid[1], 0.08)
                    self.assertGreater(apex[1], mid[1])
                    self.assertGreater(side * apex[2]["slip"], 0.11)
                    self.assertGreater(release[0], 0)
                    self.assertLess(abs(release[0] - apex[0]), 0.55)
                    self.assertGreater(settled[1], release[1])
                    self.assertLess(abs(settled[2]["slip"]), 0.04)
            apex, counter, left = run(side, 350, 1, [(12, 1, True), (4, -1, True), (19, -1, True)])
            self.assertLess(side * counter[2]["steer"], 0)
            self.assertLess(counter[0], apex[0])
            self.assertLess(left[0], 0)
            self.assertLess(side * left[2]["slip"], 0)

    def test_drift_cuts_first_right_hand_bend(self):
        self.template("marea")

        def corner(steer, ticks, drift):
            # Same ~149 km/h entry, then coast out of steering under power.
            ops = [dict(op="step", frames=550, move=[0, 1]), dict(op="state")]
            for n, x, hold in [(ticks, steer, drift), (90 - ticks, 0, False), (48, 0, False)]:
                ops.extend([dict(op="step", frames=n, move=[x, 1], jump=hold), dict(op="state")])
            return [r["snapshot"] for r in self.media(*ops)["results"]]

        entry, turn, apex, exit_row = corner(1, 25, True)
        _, grip_turn, _, _ = corner(1, 25, False)
        _, _, partial, partial_exit = corner(0.75, 32, True)
        self.assertGreater(entry["state"]["speed"], 145)
        self.assertLess(entry["state"]["lateral"], -3)
        # Check the arc from actual positions, independent of body and camera rotation.
        def offset(row):
            dx = row["at"][0] - entry["at"][0]
            dz = row["at"][2] - entry["at"][2]
            h = entry["state"]["heading"]
            return dx * math.cos(h) + dz * math.sin(h)

        self.assertGreater(offset(turn), 2.5 * offset(grip_turn))
        self.assertGreater(offset(turn), 3.5)
        self.assertLess(turn["state"]["speed"], entry["state"]["speed"])
        self.assertGreater(apex["state"]["lateral"], 5)
        self.assertLess(apex["state"]["lateral"], 6.5)
        self.assertGreater(partial["state"]["lateral"], 2)
        self.assertLess(partial["state"]["lateral"], apex["state"]["lateral"] - 1)
        for row in (exit_row, partial_exit):
            self.assertEqual(row["state"]["hits"], 0)
            self.assertGreater(row["state"]["progress"], 249)
            self.assertLess(abs(row["state"]["lateral"]), 3)

    def test_horizon_drift_boost_and_ghost(self):
        self.template("marea")
        steps = [dict(op="step", frames=300, move=[0, 1])]
        # Enter and exit on half turns to keep the slalom centred on the straight.
        for i, ticks in enumerate([15, 31, 31, 31, 31, 16]):
            side = 0.78 if i % 2 == 0 else -0.78
            steps.append(dict(op="step", move=[side, 1], frames=ticks, jump=True))
        steps.extend([dict(op="state"), dict(op="step", move=[0, 1], buttons=["N"], frames=15)])
        result = self.media(*steps)
        self.assertEqual(result["results"][0]["snapshot"]["state"]["hits"], 0)
        self.assertEqual(result["results"][0]["snapshot"]["state"]["nitro"], 1)
        self.assertEqual(result["snapshot"]["state"]["nitro"], 0)
        self.assertEqual(result["snapshot"]["state"]["boost"], 118)
        trial = self.media(dict(op="trial", inputs=[[1, 0, 0, 4], [300, 0, 1000, 0]]))["results"][0]
        self.assertEqual(trial["frame"], 301)
        self.assertFalse(trial["won"])
        self.assertGreater(len(trial["samples"]), 20)
        result = self.media(
            dict(op="rival", samples=trial["samples"]), dict(op="step", use=True, frames=265)
        )
        self.assertLess(result["snapshot"]["state"]["gap"], -3)

    def test_narae_domain_auth_and_collision(self):
        sys.path.insert(0, str(HOME / "cli"))
        from types import SimpleNamespace

        import narae
        from spec import Invalid

        for state in [dict(logged_in=False), dict(logged_in=True, admin_id="test", auth_error="offline")]:
            bird = SimpleNamespace(status=lambda: dict(base_url=narae.BASE, **state))
            with self.assertRaises(Invalid):
                narae.session(bird)
        cfg = SimpleNamespace(slug="unit-track", port=8175, update=False)
        with self.assertRaises(Invalid):
            narae.plan(cfg, dict(remote_sites=[{"slug": "unit-track"}], deployments=[]))

    def test_circuit_laps_and_sectors(self):
        self.template("marea")
        self.assertTrue((self.root / "art" / "Marea.blend").is_file())
        self.assertTrue((self.root / "showcase.json").is_file())
        finish = self.cli("simulate", "--ops", "@" + str(self.root / "route.json"))
        snap = finish["snapshot"]
        s = snap["state"]
        self.assertTrue(snap["won"])
        self.assertEqual((s["phase"], s["lap"], s["hits"]), ("finish", 3, 0))
        self.assertEqual(s["elapsed"], sum(s[f"lap{i}"] for i in range(1, 4)))
        self.assertEqual(s["best"], min(s[f"lap{i}"] for i in range(1, 4)))
        self.assertAlmostEqual(s["distance"], 3 * s["length"], delta=1.3)
        self.assertEqual(sum(e["rule"] == "split" for e in finish["events"]), 6)
        self.assertTrue(s["demo"])

    def test_circuit_inputs_and_restore(self):
        self.template("marea")

        def step(ticks, **args):
            return dict(op="step", frames=ticks, **args)

        state = self.media(step(200))["snapshot"]["state"]
        self.assertEqual(state["phase"], "ready")
        self.assertEqual(state["distance"] if "distance" in state else 0, 0)
        forward = step(350, move=[0, 1], buttons=["C"])
        save = self.base / "car.json"
        s = self.media(forward, extra=("--save", save))["snapshot"]["state"]
        self.assertFalse(s["demo"])
        self.assertGreater(s["speed"], 70)
        self.assertEqual(s["camera"], 1)
        actions = [step(16, move=[1, 1], jump=True), step(8, use=True)]
        restored = self.media(*actions, extra=("--load", save))["snapshot"]["state"]
        expected = self.media(forward, *actions)["snapshot"]["state"]
        self.assertEqual(restored["penalty"], 120)
        self.assertAlmostEqual(restored["progress"], expected["progress"], delta=0.001)
        self.assertLess(restored["speed"], 5)
        backward = self.media(step(165, move=[0, 1]), step(178, move=[0, -1]))["snapshot"]["state"]
        self.assertTrue(backward["wrong"])
        self.assertLess(backward["distance"], 0)
        self.assertEqual(backward["sector"], 0)
        self.assertEqual(backward["lap"], 1)
        self.assertEqual(backward["gear"], -1)

    def test_circuit_invalid_course(self):
        self.template("marea")
        bad = [dict(op="replace", path="/circuit/radius", value=0)]
        self.cli("patch", "-", doc=bad, fail=True)
        bad = [dict(op="replace", path="/circuit/path/0", value=[0, 0, 0])]
        self.cli("patch", "-", doc=bad, fail=True)
        self.cli("validate")

    def add(self, fields):
        return self.cli(
            "patch", "-", doc=[dict(op="add", path="/" + k, value=v) for k, v in fields.items()]
        )

    def sim(self, *ops, flags=(), fail=False):
        return self.cli("simulate", "--ops", "-", *flags, doc=list(ops), fail=fail)

    def studio(self):
        self.root = self.base / "Studio"
        self.cli("init", "--template", "studio")

    def test_blend_space_clock_and_root(self):
        self.root = self.base / "Stride"
        self.cli("init", "--template", "stride")
        save = self.base / "blend.save"
        pose = dict(op="pose", id="bot")
        inspect = dict(op="inspect", id="bot")
        mix = dict(op="blend", id="bot", input=[0.5, 0.5])
        first = self.sim(
            dict(op="place", id="bot", at=[0, 0, 0], rot=[0, 0, 0]),
            mix,
            dict(op="step", frames=12),
            pose,
            inspect,
            flags=("--save", save),
        )
        self.assertEqual(first["snapshot"]["state"], dict(plants=1, foot="L"))
        p, actor = first["results"]
        self.assertAlmostEqual(p["phase"], 0.25)
        self.assertEqual([w["weight"] for w in p["anim"]["blend"]["weights"]], [0.5, 0.5])
        for k in (0, 2):
            self.assertAlmostEqual(actor["at"][k], 0.1, places=5)
            self.assertAlmostEqual(p["joints"][3]["world"][k], 0.1, places=5)
        second = self.sim(pose, dict(op="step", frames=24), pose, inspect, flags=("--load", save))
        self.assertEqual(second["results"][0], p)
        self.assertEqual(second["snapshot"]["state"], dict(plants=2, foot="R"))
        self.assertAlmostEqual(second["results"][1]["phase"], 0.75)
        for k in (0, 2):
            self.assertAlmostEqual(second["results"][2]["at"][k], 0.3, places=5)
        samples = self.sim(
            mix,
            dict(op="step", frames=12),
            pose,
            dict(mix, input=[-0.25, 1.25]),
            pose,
            inspect,
            dict(mix, input=[100, 0], drive=False),
            pose,
            dict(op="step", frames=96),
            inspect,
        )
        a, b, stationary, c, after = samples["results"]
        self.assertAlmostEqual(a["phase"], b["phase"])
        self.assertNotEqual(a["joints"][7]["localToModel"], b["joints"][7]["localToModel"])
        self.assertEqual(len(b["anim"]["blend"]["weights"]), 3)
        self.assertAlmostEqual(sum(v["weight"] for v in b["anim"]["blend"]["weights"]), 1)
        self.assertEqual(c["clip"], "Right")
        self.assertEqual(stationary["at"], after["at"])
        self.assertEqual(samples["snapshot"]["state"]["plants"], 5)
        route = self.cli("simulate", "--ops", "@" + str(self.root / "blend.json"))
        self.assertEqual(route["snapshot"]["state"], dict(foot="L", plants=3))
        run = self.sim(dict(op="step", buttons=["L"], frames=37), pose)
        self.assertEqual(run["snapshot"]["state"]["plants"], 2)

    def test_invalid_blend_authoring(self):
        self.root = self.base / "Stride"
        self.cli("init", "--template", "stride")
        for field, value in [
            ("faces", [[0, 1, 2]]),
            ("faces", [[0, 1, 9]]),
            ("points/0/clip", "missing"),
            ("markers/0/phase", 0.9),
            ("markers/1/phase", 1),
        ]:
            self.cli(
                "patch",
                "-",
                doc=[dict(op="replace", path="/entities/bot/blendSpace/" + field, value=value)],
                fail=True,
            )
        self.sim(dict(op="blend", id="bot", input=[0, 0], phase=2), fail=True)
        self.sim(dict(op="blend", id="wall", input=[0, 0]), fail=True)

    def test_motion_matching_morph_and_restore(self):
        self.root = self.base / "Stride"
        self.cli("init", "--template", "stride")
        save = self.base / "actor.json"
        route = self.cli("simulate", "--ops", "@" + str(self.root / "route.json"), "--save", save)
        results = route["results"]
        self.assertEqual([p["clip"] for p in results[::2]], ["Walk", "Run", "Stand", "Stand"])
        self.assertEqual(results[0]["anim"]["match"]["candidates"], 48)
        self.assertGreater(results[3]["at"][0] - results[1]["at"][0], 1.6)
        self.assertEqual(results[3]["at"], results[7]["at"])
        self.assertEqual(results[6]["morphs"][1]["name"], "Smile")
        self.assertAlmostEqual(results[6]["morphs"][1]["weight"], 1)
        pose = dict(op="pose", id="bot")
        restored = self.sim(pose, dict(op="inspect", id="bot"), flags=("--load", save))["results"]
        self.assertEqual(restored[0]["morphs"], results[6]["morphs"])
        self.assertEqual(restored[1]["at"], results[7]["at"])
        control = dict(op="morph", id="bot", node=4, index=0)
        poses = self.sim(dict(op="step", frames=28), pose, dict(control, weight=0), pose, control, pose)[
            "results"
        ]
        weights = [p["morphs"][0]["weight"] for p in poses]
        self.assertGreater(weights[0], 0.96)
        self.assertEqual(weights[1], 0)
        self.assertEqual(weights[0], weights[2])
        self.sim(dict(control, index=8, weight=0.5), pose, fail=True)

    def test_virtual_import(self):
        source = self.base / "model.obj"
        source.write_text("v -1 0 0\nv 1 0 0\nv 1 2 0\nv -1 2 0\nf 1 2 3 4\n", encoding="ascii")
        target = self.base / "model.hvg"
        result = subprocess.run(
            [*CLI, "virtualize", str(source), "--out", str(target)], capture_output=True, encoding="utf8"
        )
        self.assertEqual(json.loads(result.stdout)["triangles"], 2)
        self.cli("asset", "panel", target)
        self.add({"entities/panel": dict(kind="virtual", asset="panel", mat="slate")})
        self.assertEqual(self.sim(dict(op="geometry"))["results"][0]["triangles"], 2)

    def test_geometry_residency(self):
        self.studio()
        g = dict(op="geometry")

        def move(x, z):
            return dict(op="warp", at=[x, 0, z], look=[0, 0])

        rows = self.sim(g, g, move(0, 1100), g, move(-6, -1), g, move(6, -1), g)["results"]
        self.assertEqual(rows[0]["sourceTriangles"], 32768)
        self.assertEqual(rows[1]["newPages"], 0)
        self.assertEqual(rows[2]["selected"], 1)
        self.assertGreater(rows[0]["triangles"], rows[2]["triangles"])
        self.assertGreater(rows[4]["evicted"], rows[3]["evicted"])
        self.assertTrue(all(s["resident"] <= 12 for s in rows))

    def test_async_geometry(self):
        self.studio()
        self.add({"world/geometryIO": 2})
        cold = dict(op="geometry", wait=False)
        settle = dict(op="geometry")
        a, b, c, d = self.sim(cold, settle, dict(op="warp", at=[0, 0, 1100], look=[0, 0]), cold, settle)[
            "results"
        ]
        self.assertFalse(a["ready"])
        self.assertTrue(b["ready"])
        self.assertGreater(b["selected"], 1)
        self.assertFalse(c["ready"])
        self.assertEqual(c["selected"], b["selected"])
        self.assertEqual(c["desired"], 1)
        self.assertTrue(d["ready"])
        self.assertEqual(d["selected"], 1)
        self.assertGreater(d["readBytes"], 0)

    def test_animation_graph_and_ik(self):
        self.studio()
        pose = dict(op="pose", id="bot")
        r = self.sim(
            pose,
            dict(op="step", buttons=["F"], frames=12),
            pose,
            dict(op="step", frames=18),
            pose,
            dict(op="step", buttons=["G"]),
            pose,
            flags=("--save", self.base / "pose.json"),
        )
        first, blend, lift, ik = r["results"]

        def tip(p):
            return p["joints"][2]["localToModel"]

        self.assertEqual(first["clip"], "Idle")
        self.assertEqual(blend["clip"], "Lift")
        self.assertLess(1, tip(blend)[1])
        self.assertLess(tip(blend)[1], tip(lift)[1])
        self.assertAlmostEqual(tip(lift)[1], 2.282, places=2)
        self.assertAlmostEqual(tip(ik)[0], 1, places=5)
        self.assertAlmostEqual(tip(ik)[1], 2, places=5)
        restored = self.sim(pose, flags=("--load", self.base / "pose.json"))
        self.assertEqual(restored["results"][0], ik)
        self.sim(dict(op="ik", id="bot", root=2, mid=1, tip=0, target=[0, 0, 0]), pose, fail=True)

    def test_masked_animation(self):
        self.studio()
        pose = dict(op="pose", id="bot")
        wave = dict(op="layer", id="bot", clip="Wave", weight=0.5, root=0, additive=True)
        step = dict(op="step", frames=30)
        a, b, c = self.sim(wave, step, pose, dict(wave, root=1), step, pose, dict(wave, weight=0), pose)[
            "results"
        ]
        self.assertAlmostEqual(a["joints"][2]["localToModel"][1], 0.482362, places=4)
        self.assertEqual(b["joints"][2]["localToModel"], [2, 1, 0])
        self.assertNotIn("layer", c["anim"])

    def test_ray_dispatch(self):
        self.add({"world/rayBudget": 128})
        r = self.cli(
            "capture",
            "--driver",
            "warp",
            "--no-hud",
            "--size",
            "320x180",
            "--quality",
            "low",
            "--out",
            self.base / "rt.png",
            "--ops",
            "-",
            doc=[dict(op="rt", enabled=True)],
        )
        m = r["metrics"]
        self.assertTrue(m["rt"])
        self.assertGreater(m["rayNodes"], 0)
        self.assertEqual(m["rayTriangles"], 12)

    def test_surface_transaction(self):
        result = self.cli(
            "surface", "cloth", "--preset", "weave", "--resolution", 64, "--seed", 734, "--rev", self.rev
        )
        self.assertTrue(result["committed"])
        mat = result["surface"]["material"]
        self.assertEqual(len(set(mat[k] for k in ("normal", "orm", "texture"))), 3)
        project = json.loads((self.root / "project.json").read_text("utf8"))
        for role in ("normal", "texture", "orm"):
            path = self.root / project["assets"][mat[role]]
            self.assertEqual(struct.unpack(">II", path.read_bytes()[16:24]), (64, 64))
        self.cli("surface", "cloth", "--preset", "marble", fail=True)
        self.cli("surface", "changed", "--preset", "glaze", "--rev", self.rev, fail=True)
        same = self.cli(
            "surface", "cloth", "--preset", "weave", "--resolution", 64, "--seed", 734, "--replace"
        )
        self.assertFalse(same["changed"])
        self.assertEqual(result["revision"], same["revision"])
        self.assertEqual(self.cli("undo")["revision"], self.rev)

    def test_path_maps(self):
        caps = json.loads(subprocess.check_output([*CLI, "gpu"], encoding="utf8"))["adapters"]
        sw = next((d for d in caps if d["software"] and d["compute"]), None)
        if not sw:
            self.skipTest("D3D12 WARP is unavailable")
        self.root = self.base / "Atelier"
        self.cli("init", "--template", "atelier")
        env = self.cli("get", "/materials/oxide/texture")["value"]
        self.add({"world/environment": env, "materials/ceramic/color": "#ffffff99"})
        op = dict(op="rt", enabled=True, backend="compute", textureMB=1, denoise=0, bounces=1)
        self.sim(dict(op, textureMB=0), fail=True)
        for mode in ["compute", "dxr"] if sw["inlineDXR"] else ["compute"]:
            out = self.cli(
                "capture",
                "--driver",
                "warp",
                "--quality",
                "low",
                "--size",
                "320x180",
                "--out",
                self.base / (mode + "-tex.png"),
                "--ops",
                "-",
                doc=[dict(op, backend=mode)],
            )
            m = out["metrics"]["path"]
            self.assertEqual(m["backend"], mode)
            self.assertEqual(m["maps"], 12)
            self.assertLessEqual(m["textureBytes"], 1024**2)
            self.assertGreater(m["reducedMaps"], 0)
            self.assertGreater(m["mipLevels"], m["maps"])
            self.assertTrue(m["alphaTest"])

    def test_gpu_paths(self):
        caps = json.loads(subprocess.check_output([*CLI, "gpu"], encoding="utf8"))["adapters"]
        self.assertTrue(caps)
        self.sim(dict(op="rt", enabled=True, backend="missing"), fail=True)
        self.sim(dict(op="capture", path=str(self.base / "limit.png"), warmup=4096), fail=True)
        sw = next((d for d in caps if d["software"] and d["compute"]), None)
        if not sw:
            self.skipTest("D3D12 WARP is unavailable")
        for backend in ["compute", "dxr"] if sw["inlineDXR"] else ["compute"]:
            rt = dict(op="rt", enabled=True, backend=backend, accumulate=2, bounces=1, denoise=2)
            r = self.cli(
                "capture",
                "--driver",
                "warp",
                "--no-hud",
                "--size",
                "320x180",
                "--quality",
                "low",
                "--out",
                self.base / (backend + ".png"),
                "--warmup",
                2,
                "--ops",
                "-",
                doc=[rt],
            )
            p = r["metrics"]["path"]
            self.assertEqual(p["backend"], backend)
            self.assertEqual(p["dispatches"], 2)
            self.assertEqual(p["samples"], 2)
            self.assertEqual(p["dxrBuilds"], int(backend == "dxr"))
        rt.update(backend="compute", accumulate=1)
        r = self.sim(
            rt,
            dict(op="benchmark", frames=2),
            flags=("--driver", "warp", "--size", "320x180", "--quality", "low"),
        )
        self.assertEqual(r["results"][0]["metrics"]["path"]["dispatches"], 14)

    def test_ios_project(self):
        import plistlib

        folder = self.base / "iOS"
        self.cli(
            "ios", "--out", folder, "--bundle", "dev.haeon.test", "--ops", '[{"op":"step","frames":12}]'
        )
        self.assertEqual(json.loads((folder / "game/startup.json").read_text())[0]["frames"], 12)
        with (folder / "Info.plist").open("rb") as fp:
            self.assertEqual(plistlib.load(fp)["CFBundleIdentifier"], "dev.haeon.test")
        for path in [
            "main.mm",
            "build.py",
            "copy_game.cmake",
            "world.cpp",
            "animation.cpp",
            "secondary.inl",
            "runtime.cpp",
            "runtime.hpp",
            "virtual.cpp",
            "game/game.json",
            "game/scene.vert",
            "game/scene.frag",
        ]:
            self.assertGreater((folder / path).stat().st_size, 16)

    def test_streaming_pages(self):
        self.root = self.base / "hills"
        self.cli("init", "--template", "highlands", "--side", "32", "--density", "16")
        cooked = self.cli("cook")
        self.assertEqual(cooked["tiles"], 1024)
        steps = []
        for x in [0, 832, 1408, -1100, -384, 0]:
            steps.extend(
                [
                    dict(op="warp", at=[x, 19, 0]),
                    dict(op="stream"),
                    dict(op="step", frames=160),
                    dict(
                        op="assert", check={"grounded": True, "stream.loaded": 25, "stream.bodySlots": 25}
                    ),
                ]
            )
        response = self.sim(*steps)
        self.assertGreater(response["stream"]["evicted"], 100)
        self.assertEqual(response["results"][0]["pages"], response["stream"]["pages"])
        self.assertLess(response["stream"]["peakBytes"], cooked["bytes"] * 0.04)
        demo = self.base / "portable"
        self.cli("build", "--out", demo)
        index = json.loads((demo / "game/game.json").read_text(encoding="utf8"))
        self.assertEqual(index["paging"]["path"], "pages")
        self.assertEqual(len(list((demo / "game/pages").glob("*.hpk"))), 16)
        self.assertEqual(
            subprocess.run(
                [str(demo / "Haeon.exe"), "--headless", "--frames", "10"], timeout=30
            ).returncode,
            0,
        )

    def test_explicit_tiles_and_mesh_recycling(self):
        self.add(
            {
                "world/tile": 16,
                "world/rings": 1,
                "entities/arch": dict(kind="box", at=[1, 1, 0], size=[2, 2, 2], paged=True, body="static"),
                "entities/boulder": dict(
                    kind="ball", at=[1024, 1, 0], size=[3, 3, 3], paged=True, body="static"
                ),
            }
        )
        ops = []
        for k, x in enumerate([0, 1024, 0, 1024]):
            ops.extend(
                [
                    dict(op="warp", at=[x, 0, 6]),
                    dict(op="stream"),
                    dict(op="inspect", id="arch" if not x else "boulder"),
                    dict(op="capture", path=str(self.base / f"frame{k}.png")),
                ]
            )
        res = self.sim(*ops, flags=["--driver", "warp", "--size", "320x180"])
        self.assertEqual(res["stream"]["bodySlots"], 2)
        self.assertEqual(res["stream"]["evicted"], 3)
        self.assertEqual((self.base / "frame0.png").read_bytes(), (self.base / "frame2.png").read_bytes())
        self.assertNotEqual(
            (self.base / "frame0.png").read_bytes(), (self.base / "frame1.png").read_bytes()
        )
        self.cli("patch", "-", doc=[dict(op="add", path="/entities/arch/body", value="rigid")], fail=True)

    def test_trace_and_environment(self):
        first = self.base / "light.png"
        args = ["--size", "360x180", "--panorama", "--samples", "2", "--out", first]
        report = self.cli("trace", *args)
        self.assertTrue(report["results"][0]["nodes"] > 0)
        image = first.read_bytes()
        self.cli("trace", *args)
        self.assertEqual(first.read_bytes(), image)
        self.cli("asset", "probe", first)
        self.add({"world/environment": "probe", "world/ibl": 0.88})
        self.cli("capture", "--driver", "warp", "--out", self.base / "reflection.png", "--size", "320x180")
        self.cli("trace", "--samples", "0", "--out", first, fail=True)

    def test_transactions(self):
        path = self.root / "project.json"
        before = path.read_bytes()
        bad = [
            dict(op="replace", path="/title", value="Modified"),
            dict(op="add", path="/entities/x", value={"prefab": "missing"}),
        ]
        self.cli("patch", "-", doc=bad, fail=True)
        self.assertEqual(path.read_bytes(), before)
        self.cli("patch", "-", "--dry-run", doc=bad[:1])
        self.assertEqual(path.read_bytes(), before)
        self.cli("patch", "-", "--rev", self.rev, doc=bad[:1])
        self.cli("patch", "-", "--rev", self.rev, doc=bad[:1], fail=True)
        self.assertEqual(self.cli("undo")["revision"], self.rev)
        self.cli(
            "patch", "-", doc=[dict(op="add", path="/prefabs/loop", value={"prefab": "loop"})], fail=True
        )
        self.cli(
            "patch", "-", doc=[dict(op="add", path="/assets/x", value="assets/../project.json")], fail=True
        )

    def test_continuous_contact(self):
        self.add(
            {
                "entities/panel": dict(kind="box", at=[0, 2, 0], size=[0.01, 2, 2], body="static"),
                "entities/fast": dict(
                    kind="ball",
                    at=[-3, 2, 0],
                    size=[0.2, 0.2, 0.2],
                    body="rigid",
                    ccd=True,
                    velocity=[360, 0, 0],
                    restitution=1,
                    drag=0,
                ),
            }
        )
        q = dict(op="sweep", origin=[-2, 2, 0], direction=[1, 0, 0], radius=0.1, distance=4)
        hit, state, body = self.sim(
            q, dict(op="step", frames=1), dict(op="state"), dict(op="inspect", id="fast")
        )["results"]
        self.assertEqual(hit["id"], "panel")
        self.assertAlmostEqual(hit["distance"], 1.895, places=4)
        self.assertEqual(state["physics"]["ccdHits"], 1)
        self.assertLess(body["at"][0], -3)
        self.cli("patch", "-", doc=[dict(op="add", path="/entities/panel/ccd", value=True)], fail=True)

    def test_contact_and_ray(self):
        self.add(
            {
                "entities/wall": dict(kind="box", at=[0, 1.5, 1], size=[6, 3, 1], body="static"),
                "entities/ball": dict(kind="ball", size=[1, 1, 1], at=[3, 5, 2], body="rigid"),
            }
        )
        res = self.sim(
            dict(op="step", frames=120, move=[0, 1]),
            dict(op="ray"),
            dict(op="inspect", id="ball"),
            dict(op="assert", check={"grounded": True, "snapshot.at.2": {"near": 1.84, "tolerance": 0.08}}),
        )
        self.assertEqual(res["results"][0]["id"], "wall")
        self.assertAlmostEqual(res["results"][1]["at"][1], 0.5, delta=0.055)
        self.sim(dict(op="assert", check={"snapshot.won": True}), fail=True)

    def test_streaming_rules(self):
        self.add(
            {
                "cells/hall": dict(
                    center=[0, 0, 6],
                    radius=5,
                    margin=1,
                    entities={"switch": dict(kind="marker", at=[0, 1, 6], radius=2, prompt="Open")},
                ),
                "rules/door": dict(
                    on="use",
                    target="switch",
                    once=True,
                    actions=[{"op": "add", "key": "visits", "value": 1}, {"op": "disable", "id": "switch"}],
                ),
            }
        )
        res = self.sim(
            dict(op="step", frames=12, use=True),
            dict(op="warp", at=[9, 0, 0]),
            dict(op="state"),
            dict(op="warp", at=[0, 0, 6]),
            dict(op="step", frames=2, use=True),
            dict(op="inspect", id="switch"),
        )
        self.assertEqual(res["snapshot"]["state"]["visits"], 1)
        self.assertEqual(res["results"][0]["loaded"], [])
        self.assertFalse(res["results"][1]["visible"])

    def test_nav_and_camera(self):
        self.add(
            {
                "navigation": {
                    "a": dict(at=[0, 1, 0], links=["b"]),
                    "b": dict(at=[1, 1, 0], links=["c"]),
                    "c": dict(at=[1, 1, 1], links=[]),
                },
                "entities/guide": dict(kind="marker", at=[0, 1, 0]),
                "rules/end": dict(
                    on="arrive", target="guide", actions=[dict(op="set", key="done", value=True)]
                ),
            }
        )
        res = self.sim(
            dict(op="path", at=[0, 1, 0], to="c"),
            dict(op="camera", id="guide", fov=50),
            dict(op="navigate", id="guide", to="c", speed=3),
            dict(op="step", frames=60),
            dict(op="inspect", id="guide"),
        )
        self.assertEqual(len(res["results"][0]), 3)
        self.assertEqual(res["results"][1]["at"], [1, 1, 1])
        self.assertTrue(res["snapshot"]["state"]["done"])

    def test_glb(self):
        src = self.base / "tiny.glb"
        triangle(src)
        result = self.cli("asset", "test", src)
        self.assertEqual(result["assets"]["test"]["animations"], ["Rise"])
        self.add({"entities/model": dict(kind="model", asset="test", clip="Rise")})
        self.sim(dict(op="step", frames=12), dict(op="clip", id="model", clip="Rise"))

    def test_terrain(self):
        self.add(
            {
                "entities": dict(
                    floor=dict(kind="terrain", size=[50, 1, 50], resolution=32, seed=4, body="static")
                ),
                "world/spawn": [0, 3, 2],
            }
        )
        self.sim(dict(op="step", frames=100), dict(op="assert", check={"grounded": True}))

    def test_impulse(self):
        self.add({"entities/body": dict(kind="box", body="rigid", mass=2, at=[0, 6, 0], size=[1, 1, 1])})
        r = self.sim(
            dict(op="impulse", id="body", vector=[2, 0, 0], at=[0, 6.5, 0]), dict(op="step", frames=1)
        )
        b = r["snapshot"]["bodies"]["body"]
        self.assertAlmostEqual(b["linear"][0], 1, delta=0.01)
        self.assertLess(b["angular"][2], -2.9)
        self.sim(
            dict(op="velocity", id="body", vector=[0, 0, 0]),
            dict(op="step", frames=180),
            dict(op="contacts"),
        )

    def test_reply_rename_race(self):
        from unittest.mock import patch

        with patch.object(sys, "path", [str(HOME / "cli"), *sys.path]):
            import haeon

        reply = self.base / "reply.json"
        with patch.object(
            haeon, "read", side_effect=[FileNotFoundError(), PermissionError(), {"ok": True}]
        ) as reader:
            self.assertEqual(haeon.wait_file(reply, 2), {"ok": True})
            self.assertEqual(reader.call_count, 3)
        with patch.object(haeon, "read", side_effect=PermissionError()):
            with self.assertRaises(PermissionError):
                haeon.wait_file(reply, 0)
        with patch.object(haeon, "read", side_effect=ValueError("bad reply")) as reader:
            with self.assertRaises(ValueError):
                haeon.wait_file(reply, 2)
            reader.assert_called_once()

    def test_live(self):
        sid = self.cli("live", "--headless")["session"]

        def send(*ops):
            return self.cli("send", sid, "--timeout", "6", "--ops", "-", doc=list(ops))

        try:
            send(dict(op="step", frames=20), dict(op="set", key="v", value=4))
            r = send(dict(op="state"))
            self.assertEqual(r["snapshot"]["frame"], 20)
            self.assertEqual(r["snapshot"]["state"]["v"], 4)
            self.add({"entities/foo": dict(kind="box", at=[4, 1, 3])})
            r = send(dict(op="reload"), dict(op="inspect", id="foo"))
            self.assertEqual(r["results"][0]["at"], [4, 1, 3])
            self.assertTrue(r["paused"])
        finally:
            send(dict(op="quit"))

    def test_vesper(self):
        self.root = self.base / "Vesper"
        self.cli("init", "--template", "vesper")
        save = self.base / "save.json"
        res = self.cli("simulate", "--ops", "@" + str(self.root / "route.json"), "--save", save)
        self.assertTrue(res["snapshot"]["won"])
        self.assertEqual(res["snapshot"]["state"]["light"], 3)
        self.sim(dict(op="assert", check={"snapshot.won": True}), flags=["--load", save])
        self.add({"title": "New"})
        self.sim(flags=["--load", save], fail=True)

    def test_audit(self):
        self.root = self.base / "audit"
        self.cli("init", "--template", "vesper")
        report = self.sim(dict(op="audit"))["results"][0]
        self.assertEqual(report["assets"]["tide"], ".wav")
        self.assertEqual(report["inactive"], 4)
        self.assertEqual(report["materials"], 28)

    def test_build(self):
        dst = self.base / "build"
        self.cli("build", "--out", dst)
        self.cli("build", "--out", dst, fail=True)
        self.root = dst
        self.cli("verify")
        proc = subprocess.run(
            [str(dst / "Haeon.exe"), "--headless", "--frames", "12"], cwd=self.base, timeout=15
        )
        self.assertEqual(proc.returncode, 0)
        (dst / "game/game.json").write_text("{}")
        self.cli("verify", fail=True)

    def test_foundry(self):
        self.root = self.base / "Foundry"
        self.cli("init", "--template", "foundry")
        r = self.cli("simulate", "--ops", "@" + str(self.root / "route.json"))
        self.assertEqual([e["rule"] for e in r["events"]], ["release", "impact", "elapsed"])
        self.assertEqual(r["physics"]["dynamic"], 47)
        self.assertLess(r["results"][0]["at"][1], 3)
        restore = self.base / "mid.json"
        self.sim(
            dict(op="step", frames=45), dict(op="step", frames=35, buttons=["F"]), flags=["--save", restore]
        )
        resumed = self.sim(dict(op="step", frames=225), flags=["--load", restore])
        self.assertEqual(resumed["snapshot"]["state"], r["snapshot"]["state"])

    def test_offscreen(self):
        folder = self.base / "frames"
        report = self.cli(
            "record",
            "--out",
            folder,
            "--ops",
            "-",
            "--fps",
            "30",
            "--driver",
            "warp",
            "--size",
            "384x216",
            "--quality",
            "low",
            doc=[dict(op="step", frames=4)],
        )
        self.assertEqual(report["recording"]["frames"], 2)
        for n in range(2):
            pixels = (folder / f"frame_{n:06d}.png").read_bytes()
            self.assertEqual(pixels[:8], bytes.fromhex("89504e470d0a1a0a"))
            self.assertEqual(struct.unpack(">II", pixels[16:24]), (384, 216))
            self.assertGreater(len(pixels), 2000)

    def test_rpc(self):
        lines = [
            {"id": i, "argv": ["get", str(self.root), k]}
            for i, k in enumerate(["/format", "/missing", "/title"])
        ]
        r = subprocess.run(
            [*CLI, "rpc"],
            input="".join(json.dumps(line) + "\n" for line in lines),
            capture_output=True,
            encoding="utf8",
            timeout=10,
        )
        out = list(map(json.loads, r.stdout.splitlines()))
        self.assertEqual([v["ok"] for v in out], [True, False, True])
        self.assertEqual(out[-1]["value"], self.root.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
