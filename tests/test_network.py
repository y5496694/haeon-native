"""Loopback tests against the HTTP / WebSocket server and the actual host executable."""

import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

BASE = Path(__file__).resolve().parents[1]
CLI = [sys.executable, "-B", str(BASE / "cli/haeon.py")]


def cli(*args):
    if args[0] in ("serve", "loadtest"):
        args = (*args, "--workers", Multiplayer.workers)
    response = subprocess.run([*CLI, *map(str, args)], encoding="utf8", capture_output=True, timeout=90)
    result = json.loads(response.stdout)
    assert result["ok"], result
    return result


async def wait(ws, predicate):
    for i in range(100):
        state = await ws.receive_json(timeout=8)
        if predicate(state):
            return state
    raise AssertionError("No matching authoritative update")


async def scenario(url):
    async with ClientSession() as session:
        async with session.ws_connect(url + "room") as a, session.ws_connect(url + "room") as b:
            pa = (await a.receive_json())["id"]
            pb = (await b.receive_json())["id"]
            state = await wait(a, lambda s: len(s["players"]) == 2)
            start = state["players"][pa]["at"]
            await a.send_json({"seq": 1, "move": [0, 1]})
            await b.send_json({"seq": 1, "buttons": ["F"]})
            state = await wait(a, lambda s: s["world"]["state"]["impact"])
            assert "tray" in state["world"]["hidden"]
            assert state["players"][pa]["at"][2] < start[2] - 0.25
            assert state["players"][pb]["ack"] == 1
            frame = state["world"]["frame"]
            other = await wait(b, lambda s: s["world"]["frame"] == frame)
            assert other == state, "Divergent snapshots"
            await b.send_json({"seq": 2, "at": [400, 1, 20]})
            while True:
                msg = await b.receive(timeout=5)
                if msg.type != WSMsgType.TEXT:
                    break
            assert b.close_code == 1008, b.close_code
            await wait(a, lambda s: len(s["players"]) == 1)
            async with session.ws_connect(url + "room") as c:
                await c.receive_json()
                await c.send_json({"seq": 3, "move": [0, 0]})
                await c.send_json({"seq": 2, "move": [0, 0]})
                while (await c.receive(timeout=5)).type == WSMsgType.TEXT:
                    pass
                assert c.close_code == 1008
            return dict(frame=frame, peers=2, dynamic=len(state["world"]["bodies"]), same=True)


class Multiplayer(unittest.TestCase):
    def test_host_recovery_and_sync(self):
        with tempfile.TemporaryDirectory(dir=self.game.parent) as scratch:
            result = cli(
                "loadtest",
                self.game,
                "--clients",
                16,
                "--shards",
                2,
                "--rounds",
                15,
                "--fault-round",
                4,
                "--hz",
                10,
                "--signal",
                "F",
                "released",
                "true",
                "--store",
                Path(scratch) / "game.db",
                "--durability",
                "sync",
                "--reconnect",
                "--turn-every",
                4,
            )
            first, second = result["server"]
            self.assertEqual(first["restarts"], 1)
            self.assertEqual(first["resumed_sessions"], 8)
            self.assertEqual(second["restarts"], 0)
            self.assertIsNone(second["probe"])
            for key in ("same_frame", "same_state", "same_roster", "same_bodies"):
                self.assertTrue(first["probe"][key], first["probe"])
            for stats in (first, second):
                self.assertEqual(stats["frame"], stats["durable_frame"])
                self.assertGreater(stats["commits"], 0)
            self.assertEqual(result["recovery"]["within_cm"], 16)

    def test_blend_replication(self):
        with tempfile.TemporaryDirectory(dir=self.game.parent) as scratch:
            web = Path(scratch) / "stride"
            db = Path(scratch) / "stride.db"
            cli("web", BASE / "examples/Stride", "--out", web)

            def start():
                return cli("serve", web, "--players", 2, "--store", db, "--durability", "wal")

            def check_state(world):
                ctl = world["clips"]["bot"]["anim"]["blend"]
                self.assertEqual([r["clip"] for r in ctl["weights"]], ["Walk", "Right"])
                age = world["frame"] - ctl["start"]
                self.assertEqual(world["state"]["plants"], (age + 12) // 24)
                return age

            async def observe(url):
                async with ClientSession() as session:
                    async with session.ws_connect(url + "room") as a, session.ws_connect(url + "room") as b:
                        await a.receive_json()
                        await b.receive_json()
                        await a.send_json(dict(seq=1, buttons=["L"]))
                        msg = await wait(a, lambda r: r["world"]["state"]["plants"] >= 2)
                        frame = msg["world"]["frame"]
                        other = await wait(b, lambda r: r["world"]["frame"] == frame)
                        self.assertEqual(other["world"], msg["world"])
                        return check_state(msg["world"])

            srv = start()
            try:
                elapsed = asyncio.run(observe(srv["url"]))
            finally:
                cli("server", srv["session"], "--stop")
            srv = start()
            try:
                restored = cli("join", srv["url"])
                self.assertGreater(check_state(restored["world"]), elapsed)
            finally:
                cli("server", srv["session"], "--stop")

    def test_checkpoint(self):
        with tempfile.TemporaryDirectory(dir=self.game.parent) as scratch:
            db = Path(scratch) / "game.db"
            backup = Path(scratch) / "backup.db"
            profile = Path(scratch) / "one.profile"
            srv = cli("serve", self.game, "--players", 2, "--store", db)
            try:
                step = cli(
                    "join",
                    srv["url"],
                    "--profile",
                    profile,
                    "--ops",
                    json.dumps([dict(op="step", buttons=["F"])]),
                )
                report = cli("server", srv["session"], "--checkpoint")
                saved = report["checkpoint"]["frames"][0]
                self.assertGreaterEqual(saved, step["world"]["frame"])
                cli("storage", db, "--backup", backup)
                world = cli("storage", backup)["worlds"][0]
                self.assertEqual(world["players"], 1)
                self.assertGreaterEqual(world["frame"], saved)
            finally:
                cli("server", srv["session"], "--stop")
            srv = cli("serve", self.game, "--players", 2, "--store", backup)
            try:
                second = cli("join", srv["url"], "--profile", profile)
                self.assertTrue(second["resumed"])
                self.assertTrue(second["world"]["state"]["released"])
            finally:
                cli("server", srv["session"], "--stop")

    def test_sync_interrupted_supervisor(self):
        self.interrupt_supervisor("sync")

    def test_wal_interrupted_supervisor(self):
        self.interrupt_supervisor("wal")

    def interrupt_supervisor(self, mode):
        import time

        async def submit(url, **fields):
            async with ClientSession() as http:
                async with http.get(url + "room.json") as r:
                    rev = (await r.json())["revision"]
                async with http.post(
                    url + "input",
                    headers={"X-Haeon-Profile": "a" * 64},
                    json=dict(revision=rev, input=dict(seq=1, **fields)),
                ) as r:
                    self.assertEqual(r.status, 200)
                    return await r.json()

        with tempfile.TemporaryDirectory(dir=self.game.parent) as scratch:
            job = Path(scratch)
            db = job / "game.db"
            cfg = dict(
                root=str(self.game),
                players=2,
                workers=0,
                bind="127.0.0.1",
                port=0,
                shards=1,
                hz=10,
                interest=0,
                store=str(db),
                durability=mode,
                restarts=3,
            )
            (job / "config.json").write_text(json.dumps(cfg), encoding="utf8")
            with subprocess.Popen([sys.executable, "-B", str(BASE / "cli/room.py"), str(job)]) as proc:
                try:
                    ready = job / "ready.json"
                    deadline = time.monotonic() + 30
                    while not ready.exists():
                        self.assertIsNone(proc.poll())
                        self.assertLess(time.monotonic(), deadline)
                        time.sleep(0.02)
                    url = json.loads(ready.read_text(encoding="utf8"))["url"]
                    first = asyncio.run(submit(url, buttons=["F"], look=[9, 21]))
                finally:
                    proc.kill()
                    proc.wait(timeout=10)
            self.assertFalse((job / "closed").exists())
            world = cli("storage", db)["worlds"][0]
            self.assertGreaterEqual(world["frame"], first["world"]["frame"])
            srv = cli("serve", self.game, "--players", 2, "--store", db, "--durability", mode)
            try:
                second = asyncio.run(submit(srv["url"]))
                self.assertTrue(second["resumed"])
                self.assertEqual(first["id"], second["id"])
                self.assertEqual(second["players"][first["id"]]["look"], [9, 21])
                self.assertTrue(second["world"]["state"]["released"])
            finally:
                cli("server", srv["session"], "--stop")

    def test_persistent_shards(self):
        with tempfile.TemporaryDirectory(dir=self.game.parent) as tmp:
            path = Path(tmp)
            store = path / "save.db"
            profile = path / "profile"
            backup = path / "backup.db"

            def start(db):
                return cli(
                    "serve", self.game, "--players", 4, "--shards", 2, "--store", db, "--interest", 12
                )

            def play(server, *ops, shard=1):
                r = cli(
                    "join", server["url"], "--shard", shard, "--profile", profile, "--ops", json.dumps(ops)
                )
                self.assertNotIn("checkpoint", r)
                self.assertNotIn("inside", r["self"])
                return r

            srv = start(store)
            try:
                a = play(
                    srv, dict(op="step", buttons=["F"], move=[0, 1], frames=24), dict(op="step", frames=48)
                )
                self.assertTrue(a["world"]["hidden"].get("tray"))
                self.assertFalse(a["resumed"])
                b = play(srv, shard=0)
                self.assertFalse(b["world"]["hidden"].get("tray"))
                self.assertFalse(b["resumed"])
            finally:
                cli("server", srv["session"], "--stop")
            report = cli("storage", store, "--backup", backup)
            self.assertEqual([w["players"] for w in report["worlds"]], [1, 1])
            srv = start(backup)
            try:
                c = play(srv)
                self.assertTrue(c["resumed"])
                self.assertEqual(c["id"], a["id"])
                self.assertNotEqual(c["id"], b["id"])
                self.assertTrue(c["world"]["hidden"].get("tray"))
                self.assertGreater(c["world"]["frame"], a["world"]["frame"])
                self.assertAlmostEqual(c["self"]["at"][2], a["self"]["at"][2], places=3)
                self.assertNotAlmostEqual(c["self"]["at"][2], b["self"]["at"][2], places=1)
            finally:
                cli("server", srv["session"], "--stop")

    @unittest.skipUnless(sys.platform == "win32", "WinHTTP desktop player")
    def test_desktop_resume(self):
        with tempfile.TemporaryDirectory(dir=self.game.parent) as scratch:
            token = Path(scratch) / "player.profile"
            store = Path(scratch) / "game.db"
            srv = cli("serve", self.game, "--players", 2, "--store", store)
            try:
                ops = json.dumps(
                    [dict(op="step", buttons=["F"], move=[0, 1], frames=21), dict(op="step", frames=48)]
                )
                initial = cli("join", srv["url"], "--profile", token, "--ops", ops)
            finally:
                cli("server", srv["session"], "--stop")
            srv = cli("serve", self.game, "--players", 2, "--store", store)
            try:
                desktop = cli(
                    "run",
                    BASE / "examples/Foundry",
                    "--mute",
                    "--connect",
                    srv["url"],
                    "--updates",
                    5,
                    "--profile",
                    token,
                )
                self.assertTrue(desktop["resumed"])
                self.assertTrue(desktop["state"]["impact"])
                self.assertAlmostEqual(initial["self"]["at"][2], desktop["at"][2], places=3)
                guest = cli(
                    "run", BASE / "examples/Foundry", "--mute", "--connect", srv["url"], "--updates", 3
                )
                self.assertFalse(guest["resumed"])
            finally:
                cli("server", srv["session"], "--stop")
            self.assertEqual(cli("storage", store)["worlds"][0]["players"], 1)

    def test_interest_and_deltas(self):
        import zlib

        srv = cli("serve", self.game, "--players", 2, "--interest", 0.25)

        async def run():
            async with ClientSession() as session:
                async with (
                    session.ws_connect(srv["url"] + "room", protocols=["haeon.pack.v1"]) as first,
                    session.ws_connect(srv["url"] + "room") as second,
                ):
                    a = (await first.receive_json())["id"]
                    b = (await second.receive_json())["id"]
                    state = await second.receive_json(timeout=5)
                    self.assertEqual(list(state["players"]), [b])
                    before = None
                    patches = 0
                    for i in range(45):
                        msg = json.loads(zlib.decompress(await first.receive_bytes(timeout=5)))
                        self.assertEqual(list(msg["players"]), [a])
                        self.assertNotIn("checkpoint", msg)
                        if "base" in msg:
                            self.assertEqual(msg["base"], before)
                            patches += 1
                        before = msg["world"]["frame"]
                    self.assertGreater(patches, 40)
                    self.assertLess(patches, 44)

        try:
            asyncio.run(run())
        finally:
            cli("server", srv["session"], "--stop")

    def test_no_disk_recovery(self):
        r = cli(
            "loadtest",
            self.game,
            "--clients",
            6,
            "--rounds",
            10,
            "--fault-round",
            3,
            "--signal",
            "F",
            "released",
            "true",
        )
        stats = r["server"][0]
        self.assertEqual(r["drivers"], 1)
        self.assertEqual(r["acknowledgments"], 60)
        self.assertEqual(stats["resumed_sessions"], 6)
        self.assertIsNone(stats["durable_frame"])
        self.assertEqual(stats["commits"], 0)

    def test_uneven_distribution(self):
        with tempfile.TemporaryDirectory(dir=self.game.parent) as scratch:
            r = cli(
                "loadtest",
                self.game,
                "--clients",
                17,
                "--shards",
                3,
                "--rounds",
                10,
                "--hz",
                10,
                "--signal",
                "F",
                "released",
                "true",
                "--store",
                Path(scratch) / "worlds.db",
                "--parallel-shards",
                "--reconnect",
            )
            self.assertEqual(r["drivers"], 3)
            self.assertEqual(r["acknowledgments"], 170)
            self.assertEqual(r["connections_by_shard"], [6, 6, 5])
            self.assertEqual(r["confirmations_by_shard"], [6, 6, 5])
            self.assertEqual(r["recovery"]["profiles"], 17)
            self.assertEqual(r["recovery"]["worlds"], 3)
            self.assertTrue(r["recovery"]["shared_state_checked"])

    def test_persistent_load(self):
        with tempfile.TemporaryDirectory(dir=self.game.parent) as scratch:
            result = cli(
                "loadtest",
                self.game,
                "--clients",
                32,
                "--rounds",
                10,
                "--turn-every",
                5,
                "--signal",
                "F",
                "released",
                "true",
                "--store",
                Path(scratch) / "players.db",
                "--reconnect",
                "--hz",
                10,
            )
            self.assertEqual(result["state_witnesses"], 32)
            stats = result["server"][0]
            self.assertEqual(stats["target_hz"], 10)
            self.assertGreater(stats["tick_hz"], 0)
            self.assertAlmostEqual(stats["simulation_hz"], 6 * stats["tick_hz"], delta=0.01)
            self.assertGreaterEqual(stats["total_p95_ms"], stats["host_p95_ms"])
            self.assertIn("coalesced", stats)
            self.assertEqual(len(stats["delivery"]), max(1, self.workers))
            self.assertGreaterEqual(result["received"], 32 * 9)
            self.assertGreater(result["slowest_hz"], 0)
            self.assertEqual(result["turn_every"], 5)
            self.assertEqual(result["workers"], self.workers)
            self.assertGreaterEqual(sum(e["packets"] for e in stats["delivery"]), result["received"])
            self.assertEqual(result["recovery"]["profiles"], 32)
            self.assertEqual(result["recovery"]["within_cm"], 32)
            self.assertTrue(result["recovery"]["shared_state_checked"])

    def test_native_and_websocket(self):
        srv = cli("serve", self.game, "--players", 4)
        url = srv["url"]

        async def run():
            async with ClientSession() as http, http.ws_connect(url + "room") as socket:
                first = (await socket.receive_json())["id"]
                headers = {"X-Haeon-Profile": "d" * 64}
                async with http.get(url + "room.json") as info:
                    revision = (await info.json())["revision"]

                async def submit(k, code=200, **extra):
                    message = {"input": {"seq": k, **extra}, "revision": revision}
                    async with http.post(url + "input", headers=headers, json=message) as r:
                        self.assertEqual(r.status, code)
                        if code == 200:
                            return await r.json()

                await submit(1, 400, at=[0, 1, 0])
                state = await submit(1, buttons=["F"])
                self.assertNotIn("checkpoint", state)
                self.assertIn(first, state["players"])
                self.assertEqual(state["players"][state["id"]]["ack"], 1)
                await submit(1, 400)
                await wait(socket, lambda m: m["world"]["state"]["impact"])
                if sys.platform == "win32":
                    worker = asyncio.create_task(
                        asyncio.to_thread(
                            cli,
                            "run",
                            BASE / "examples/Foundry",
                            "--mute",
                            "--connect",
                            url,
                            "--updates",
                            12,
                        )
                    )
                    # Drain full snapshots during process startup, just as the browser does.
                    while not worker.done():
                        await socket.receive_json(timeout=8)
                    client = await worker
                    self.assertGreaterEqual(client["players"], 2)
                    self.assertTrue(client["state"]["impact"])
                    self.assertEqual(client["updates"], 12)
                self.assertTrue((await submit(2))["world"]["state"]["impact"])
                await wait(socket, lambda m: len(m["players"]) == 1)

        try:
            asyncio.run(run())
        finally:
            cli("server", srv["session"], "--stop")

    def test_concurrent_profile_and_static_files(self):
        srv = cli("serve", self.game, "--players", 8, "--shards", 2)

        async def run():
            async with ClientSession() as http:
                async with http.get(srv["url"] + "game.json") as response:
                    self.assertEqual(response.status, 200)
                    revision = (await response.json())["revision"]
                async with http.get(srv["url"] + "haeon.wasm", headers={"Range": "bytes=0-3"}) as response:
                    self.assertEqual(response.status, 206)
                    self.assertEqual(await response.read(), b"\x00asm")
                url = srv["url"] + "room?shard=1"
                from aiohttp import WSServerHandshakeError

                protocols = ["haeon", "session." + "b" * 64]
                async with http.ws_connect(url, protocols=protocols) as first:
                    hello = await first.receive_json()
                    self.assertEqual(hello["revision"], revision)
                    self.assertEqual(hello["shard"], 1)
                    with self.assertRaises(WSServerHandshakeError) as err:
                        await http.ws_connect(url, protocols=protocols)
                    self.assertEqual(err.exception.status, 409)
                    async with http.ws_connect(srv["url"] + "room") as second:
                        self.assertEqual((await second.receive_json())["shard"], 0)
                        async with http.get(srv["url"] + "room.json") as info:
                            self.assertEqual((await info.json())["shards"], [1, 1])
                        await second.send_json(dict(seq=1, buttons=["F"]))
                        await wait(second, lambda x: x["world"]["state"]["released"])
                        other = await wait(first, lambda x: x["world"]["frame"] >= 6)
                        self.assertFalse(other["world"]["state"]["released"])

        try:
            asyncio.run(run())
        finally:
            self.assertTrue(cli("server", srv["session"], "--stop")["closed"])

    def test_room(self):
        srv = cli("serve", self.game, "--players", 4)
        try:
            print(json.dumps(asyncio.run(scenario(srv["url"]))))
            result = cli(
                "join", srv["url"], "--ops", json.dumps([dict(op="step", frames=12), dict(op="state")])
            )
            self.assertEqual(result["self"]["ack"], 4)
        finally:
            self.assertTrue(cli("server", srv["session"], "--stop")["closed"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("game", type=Path, help="Web export of Foundry")
    p.add_argument("--workers", type=int, default=0)
    options = p.parse_args()
    Multiplayer.game = options.game.resolve()
    Multiplayer.workers = options.workers
    unittest.main(argv=[__file__], verbosity=2)
