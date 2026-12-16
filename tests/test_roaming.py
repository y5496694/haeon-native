"""Integration tests for the fleet coordinator, authoritative transfers and failover."""

import argparse
import asyncio
import json
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import test_network
from aiohttp import ClientSession, WSServerHandshakeError
from test_network import CLI, cli, wait


def reject(*args):
    process = subprocess.run([*CLI, *map(str, args)], encoding="utf8", capture_output=True, timeout=35)
    assert process.returncode == 2 and not json.loads(process.stdout)["ok"], process.stdout
    return json.loads(process.stdout)["message"]


class Travel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=self.game.parent)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / "world.db"
        self.profile = self.root / "user.profile"
        self.profile.write_text("b" * 64, encoding="ascii")
        self.sessions = []

        def stop():
            for server in reversed(self.sessions):
                cli("server", server["session"], "--stop")

        self.addCleanup(stop)

    def start(self, *extra, players=4, db=None):
        server = cli(
            "serve",
            self.game,
            "--players",
            players,
            "--shards",
            2,
            "--store",
            db or self.db,
            "--roaming",
            *extra,
        )
        self.sessions.append(server)
        self.srv = server
        self.where = ("travel", server["session"], "--profile", self.profile)
        return server["url"]

    def close(self, server):
        result = cli("server", server["session"], "--stop")
        self.sessions.remove(server)
        return result

    def node(self, key):
        node = cli("node", self.game, "--key", key, "--slots", 2)
        self.sessions.append(node)
        return node

    def test_distributed_live_transfer_and_loss(self):
        key = self.root / "private.key"
        a, b = self.node(key), self.node(key)
        pool = self.root / "pool.json"
        pool.write_text(json.dumps([dict(url=s["url"], key=key.name) for s in [a, b]]))
        url = self.start("--nodes", pool)
        self.assertEqual(self.srv["durability"], "wal")

        async def run():
            async with ClientSession() as http:
                with self.assertRaises(WSServerHandshakeError) as err:
                    await http.ws_connect(a["url"] + "simulation")
                self.assertEqual(err.exception.status, 403)
                async with http.ws_connect(
                    url + "room?shard=0", protocols=["haeon", "session." + "b" * 64]
                ) as p:
                    hello = await p.receive_json()
                    uid = hello["id"]
                    await p.send_json(dict(seq=1, look=[6, 32], buttons=["F"]))
                    first = await wait(p, lambda v: v["players"][uid]["ack"] == 1)
                    self.assertTrue(first["world"]["state"]["released"])
                    self.assertEqual(first["zone"], 0)
                    op = (
                        *self.where,
                        "--from-shard",
                        0,
                        "--to",
                        1,
                        "--at",
                        1,
                        0.05,
                        10,
                        "--request",
                        "walk01",
                    )
                    moved = await asyncio.to_thread(cli, *op)
                    self.assertFalse(moved["replayed"])
                    switched = await wait(p, lambda d: d["zone"] == 1)
                    self.assertFalse(switched["world"]["state"]["released"])
                    self.assertEqual(switched["players"][uid]["look"], [6, 32])
                    self.assertAlmostEqual(switched["players"][uid]["at"][0], 1, places=3)
                    self.assertNotIn("checkpoint", switched)
                    await p.send_json(dict(seq=2, look=[8, -34]))
                    await wait(p, lambda d: d["players"][uid]["ack"] == 2)
                    with self.assertRaises(WSServerHandshakeError) as err:
                        await http.ws_connect(
                            url + "room?shard=0", protocols=["haeon", "session." + "b" * 64]
                        )
                    self.assertEqual(err.exception.status, 409)
                    await asyncio.to_thread(self.close, b)
                    await p.send_json(dict(seq=3))
                    last = await wait(p, lambda d: d["players"][uid]["ack"] == 3)
                    self.assertEqual(last["zone"], 1)
                    self.assertEqual(last["players"][uid]["look"], [8, -34])
                    replay = await asyncio.to_thread(cli, *op)
                    self.assertTrue(replay["replayed"])
                    self.assertEqual(replay["source_frame"], moved["source_frame"])
                    await asyncio.to_thread(reject, *op, "--at", 4, 0, 10)
                    return uid

        uid = asyncio.run(run())
        report = self.close(self.srv)["metrics"]["shards"]
        self.assertEqual(report[0]["node_changes"], 0)
        self.assertEqual(report[1]["node_changes"], 1)
        self.assertEqual(report[1]["node"], 0)
        self.assertEqual(report[1]["resumed_sessions"], 1)
        backup = self.root / "copy.db"
        data = cli("storage", self.db, "--backup", backup)
        self.assertEqual(data["profiles_by_shard"], [0, 1])
        self.assertEqual(data["transfers"], 1)
        url = self.start(db=backup)
        again = cli("join", url, "--profile", self.profile, "--shard", 0)
        self.assertTrue(again["resumed"])
        self.assertEqual(again["id"], uid)
        self.assertEqual(again["shard"], 1)
        replay = cli(*self.where, "--from-shard", 0, "--to", 1, "--at", 1, 0.05, 10, "--request", "walk01")
        self.assertTrue(replay["replayed"])

    def test_full_world_and_atomic_rollback(self):
        url = self.start(players=1)
        player = cli("join", url, "--profile", self.profile)
        op = (*self.where, "--from-shard", 0, "--to", 1, "--request", "retry")

        async def full():
            async with ClientSession() as client, client.ws_connect(url + "room?shard=1") as guest:
                await guest.receive_json()
                self.assertIn("full", await asyncio.to_thread(reject, *op))

        asyncio.run(full())
        self.assertEqual(cli(*self.where)["shard"], 0)
        # Make receipt insertion fail *after* updating the profile row.
        with closing(sqlite3.connect(self.db)) as db:
            db.execute(
                "CREATE TRIGGER refuse BEFORE INSERT ON transfers BEGIN SELECT RAISE(ABORT,'rollback test'); END"
            )
            self.assertIn("rollback test", reject(*op))
            self.assertEqual(cli(*self.where)["shard"], 0)
            db.execute("DROP TRIGGER refuse")
        receipt = cli(*op)
        self.assertFalse(receipt["replayed"])
        self.assertEqual(cli(*op)["replayed"], True)
        self.assertEqual(cli(*self.where)["shard"], 1)
        reverse = cli("travel", self.srv["session"], "--player", player["id"], "--from-shard", 1, "--to", 0)
        self.assertEqual(reverse["to"], 0)
        self.assertTrue(cli(*op)["replayed"])
        self.assertEqual(cli(*self.where)["shard"], 0)
        self.assertEqual(cli("storage", self.db)["profiles_by_shard"], [1, 0])

    def test_party_offline_offset_and_receipt(self):
        url = self.start()
        a = cli("join", url, "--profile", self.profile)
        b = cli(
            "join",
            url,
            "--profile",
            self.root / "other.profile",
            "--ops",
            json.dumps([dict(op="step", frames=9, move=[0, 1])]),
        )
        op = ("travel", self.srv["session"], "--from-shard", 0, "--to", 1, "--request", "both")
        reject(*op, "--party", json.dumps([a["id"], a["id"]]))
        self.assertEqual(cli("storage", self.db)["profiles_by_shard"], [2, 0])
        op = (*op, "--at", 1, 1, 10, "--party", json.dumps([a["id"], b["id"]]))
        with closing(sqlite3.connect(self.db)) as db:
            at = lambda uid: json.loads(
                db.execute("SELECT state FROM peers WHERE uid=?", (uid,)).fetchone()[0]
            )["at"]
            ai, bi = at(a["id"]), at(b["id"])
            self.assertFalse(cli(*op)["replayed"])
            self.assertTrue(cli(*op)["replayed"])
            ao, bo = at(a["id"]), at(b["id"])
            self.assertEqual(ao, [1, 1, 10])
            for i in range(3):
                self.assertAlmostEqual(bi[i] - ai[i], bo[i] - ao[i])
            self.assertEqual(cli("storage", self.db)["profiles_by_shard"], [0, 2])

    def test_automatic_portal_native_and_socket(self):
        gates = self.root / "gates.json"
        gate = dict(id="out", source=0, to=1, at=[0, 0, 12.2], radius=0.4, arrival=[2, 0.05, 10])
        gates.write_text(json.dumps([gate]))
        url = self.start("--portals", gates)

        async def run():
            async with ClientSession() as client:
                async with client.ws_connect(
                    url + "room?shard=0", protocols=["haeon", "session." + "b" * 64]
                ) as sock:
                    uid = (await sock.receive_json())["id"]
                    state = await wait(sock, lambda x: x["zone"] == 1)
                    self.assertAlmostEqual(state["players"][uid]["at"][0], 2, places=4)
                async with client.get(url + "room.json") as cfg:
                    revision = (await cfg.json())["revision"]

                async def submit(n):
                    async with client.post(
                        url + "input?shard=0",
                        json=dict(revision=revision, input=dict(seq=n)),
                        headers={"X-Haeon-Profile": "d" * 64},
                    ) as r:
                        self.assertEqual(r.status, 200)
                        return await r.json()

                first = await submit(1)
                for seq in range(2, 8):
                    state = await submit(seq)
                    if state["zone"] == 1:
                        break
                self.assertEqual(first["id"], state["id"])
                self.assertEqual(state["zone"], 1)
                self.assertEqual(state["players"][first["id"]]["ack"], seq)

        asyncio.run(run())
        self.assertEqual(cli("storage", self.db)["profiles_by_shard"], [0, 2])
        self.assertEqual(cli("storage", self.db)["transfers"], 2)
        self.close(self.srv)
        gates.write_text(
            json.dumps(
                [gate, dict(id="in", source=1, to=0, at=gate["arrival"], radius=1, arrival=[0, 0, 0])]
            )
        )
        self.assertIn(
            "immediately",
            reject(
                "serve",
                self.game,
                "--players",
                4,
                "--shards",
                2,
                "--roaming",
                "--store",
                self.db,
                "--portals",
                gates,
            ),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("game", type=Path)
    p.add_argument("--workers", type=int, default=0)
    args = p.parse_args()
    Travel.game = args.game.resolve()
    test_network.Multiplayer.workers = args.workers
    unittest.main(argv=[__file__], verbosity=2)
