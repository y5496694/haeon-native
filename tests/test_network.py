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
    Multiplayer.game = p.parse_args().game.resolve()
    unittest.main(argv=[__file__], verbosity=2)
