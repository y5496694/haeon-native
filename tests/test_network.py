"""Loopback tests against the HTTP / WebSocket server and the actual host executable."""

import argparse
import asyncio
import json
import subprocess
import sys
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
