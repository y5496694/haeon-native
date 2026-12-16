"""Exercise the real coordinator processes, protocol and SQLite crash boundaries."""

import argparse
import asyncio
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import test_network
from aiohttp import ClientSession
from test_network import BASE, cli
from test_roaming import reject

sys.path.insert(0, str(BASE / "cli"))
from spec import Invalid
from storage import Store, inspect_store


class Replicas(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(dir=self.game.parent)
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.a, self.b = self.root / "a.db", self.root / "b.db"

    def pair(self, a, b, mode="wal"):
        store = Store(a, "revision", 2, mode, True, b)
        self.addCleanup(store.close)
        return store

    def test_partial_wal_and_move(self):
        # The snapshots emulate either file being a commit behind. Restore both
        # orders including the ownership update and the transfer receipt.
        store = self.pair(self.a, self.b)
        prior = self.root / "prior.db"
        inspect_store(self.a, backup=prior)
        store.commit([(0, {"frame": 6}, {"p": {"ack": 4}}, {"guest": {"ack": 3}})])
        store.close()
        self.assertFalse(inspect_store(prior, compare=self.b)["comparison"]["equal"])
        store = self.pair(prior, self.b)
        self.assertTrue(store.repaired)
        self.assertEqual(store.temporary(0, "guest")["ack"], 3)
        store.transfer({"p": {"ack": 4}}, dict(source=0, to=1, request="r", id="p"), "check")
        store.close()
        store = self.pair(self.b, self.a)
        self.assertTrue(store.repaired)
        self.assertEqual(store.location("p"), 1)
        self.assertTrue(store.receipt("r", "check")["replayed"])
        self.assertTrue(inspect_store(self.a, compare=self.b)["comparison"]["equal"])

    def test_refuse_conflict_and_rollback(self):
        store = self.pair(self.a, self.b, "sync")
        with self.assertRaises(sqlite3.OperationalError):
            Store(self.b, "revision", 2, "sync", True, self.a)
        store.commit([(0, {"frame": 9}, {"p": {"ack": 1}}, {})])
        store.db.execute(
            "CREATE TRIGGER twin.stop_writes BEFORE INSERT ON worlds BEGIN SELECT RAISE(ABORT,'storage fault'); END"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            store.commit([(0, {"frame": 10}, {}, {})])
        self.assertEqual(json.loads(store.world(0))["frame"], 9)
        store.close()
        with closing(sqlite3.connect(self.b)) as db, db:
            db.execute("UPDATE worlds SET frame=77")
        with self.assertRaisesRegex(Invalid, "Divergent"):
            self.pair(self.a, self.b)
        self.assertFalse(inspect_store(self.a, compare=self.b)["comparison"]["equal"])
        replacement = self.root / "new.db"
        pair = self.pair(replacement, self.a)
        self.assertEqual(pair.peer(0, "p")["ack"], 1)

    def counter(self):
        project = self.root / "counter"
        game = self.root / "web"
        project.mkdir()
        doc = json.loads((BASE / "examples/Foundry/project.json").read_text(encoding="utf8"))
        doc["state"]["count"] = 0
        doc["rules"]["count"] = dict(
            on="release", once=False, actions=[dict(op="add", key="count", value=1)]
        )
        (project / "project.json").write_text(json.dumps(doc), encoding="utf8")
        cli("web", project, "--out", game)
        return game

    def test_commit_before_delivery(self):
        check = cli(
            "loadtest",
            self.counter(),
            "--store",
            self.a,
            "--mirror",
            self.b,
            "--shards",
            2,
            "--clients",
            12,
            "--idle-hz",
            5,
            "--body-precision",
            3,
            "--rounds",
            12,
            "--roaming",
            "--signal",
            "F",
            "count",
            "1",
            "--failover-round",
            1,
            "--reconnect",
        )
        self.assertEqual(check["storage"]["profile_format"], "pages")
        self.assertEqual(check["coordinator"]["resumed"], 12)
        self.assertEqual(check["coordinator"]["exit_code"], 87)
        self.assertGreater(check["coordinator"]["deduplicated"], 0)
        self.assertEqual(check["acknowledgments"], 144)
        self.assertEqual(check["recovery"]["within_cm"], 12)
        self.assertTrue(check["comparison"]["equal"])
        with closing(sqlite3.connect(self.a)) as db:
            counts = [json.loads(s)["state"]["count"] for (s,) in db.execute("SELECT state FROM worlds")]
        self.assertEqual(counts, [1, 1])

    def test_pending_limit_is_local(self):
        from collections import deque
        from types import SimpleNamespace

        from standby import Sessions

        hub = Sessions({})
        sent = []
        hub.delivery.workers = [SimpleNamespace(channel=SimpleNamespace(send=sent.append))]
        for uid in ["slow", "other"]:
            hub.links[uid] = dict(shard=0, events=deque())
        for seq in range(1, 516):
            hub.input(0, "slow", dict(seq=seq))
        hub.input(0, "other", dict(seq=1))
        self.assertEqual(len(hub.links["slow"]["events"]), 512)
        self.assertEqual(sent, [dict(op="disconnect", shard=0, uid="slow")])
        self.assertEqual(hub.links["other"]["events"][0]["seq"], 1)

    def test_inflight_native(self):
        from standby import supervise

        game = self.counter()

        async def exercise():
            cfg = dict(
                root=str(game),
                players=2,
                shards=1,
                store=str(self.a),
                mirror=str(self.b),
                durability="wal",
                interest=0,
                hz=20,
                bind="127.0.0.1",
                port=0,
                failover_round=1,
                failover_stage="between",
                workers=test_network.Multiplayer.workers,
            )
            job = self.root / "job"
            job.mkdir()
            (job / "config.json").write_text(json.dumps(cfg))
            task = asyncio.create_task(supervise(job))
            try:
                async with asyncio.timeout(40):
                    while not (job / "ready.json").exists():
                        if task.done():
                            await task
                        await asyncio.sleep(0.05)
                info = json.loads((job / "ready.json").read_text())
                async with ClientSession() as http:
                    for seq in [1, 2]:
                        data = dict(revision=info["revision"], input=dict(seq=seq, buttons=["F"]))
                        async with http.post(
                            info["url"] + "input", headers={"X-Haeon-Profile": "d" * 64}, json=data
                        ) as resp:
                            self.assertEqual(resp.status, 200)
                            state = await resp.json()
                            self.assertEqual(state["players"][state["id"]]["ack"], seq)
                            self.assertEqual(state["world"]["state"]["count"], seq)
            finally:
                (job / "stop").touch()
                await task
            report = json.loads((job / "standby.json").read_text())
            self.assertTrue(report["repaired"])
            self.assertEqual(report["exit_code"], 87)

        asyncio.run(exercise())

    def test_buffer_guest_before_commit(self):
        result = cli(
            "loadtest",
            self.game,
            "--store",
            self.a,
            "--mirror",
            self.b,
            "--clients",
            6,
            "--rounds",
            10,
            "--signal",
            "F",
            "released",
            "true",
            "--failover-round",
            1,
            "--failover-stage",
            "before",
        )
        self.assertEqual(result["coordinator"]["resumed"], 6)
        self.assertGreater(result["coordinator"]["replayed"], 0)
        self.assertEqual(result["state_witnesses"], 6)
        self.assertEqual(inspect_store(self.a)["profiles_by_shard"], [0])

    def test_live_switch(self):
        srv = cli(
            "serve",
            self.game,
            "--players",
            6,
            "--store",
            self.a,
            "--mirror",
            self.b,
            "--shards",
            2,
            "--roaming",
        )
        server = ("server", srv["session"])
        try:
            self.assertTrue(srv["mirrored"])
            self.assertEqual(srv["durability"], "wal")
            self.assertEqual(srv["profile_format"], "pages")

            async def run():
                url = srv["url"]
                async with (
                    ClientSession() as http,
                    http.ws_connect(url + "room?shard=0", protocols=["haeon", "session." + "e" * 64]) as ws,
                    http.ws_connect(url + "room?shard=1") as guest,
                ):
                    player = (await ws.receive_json())["id"]
                    anon = (await guest.receive_json())["id"]
                    # Keep draining both sockets while the CLI issues travel/switch commands.
                    latest = {}
                    changed = asyncio.Event()

                    async def consume(sock):
                        while True:
                            latest[sock] = await sock.receive_json(timeout=12)
                            changed.set()

                    readers = {sock: asyncio.create_task(consume(sock)) for sock in (ws, guest)}

                    async def observe(sock, predicate):
                        async with asyncio.timeout(12):
                            while sock not in latest or not predicate(latest[sock]):
                                if readers[sock].done():
                                    await readers[sock]
                                changed.clear()
                                await changed.wait()
                            return latest[sock]

                    try:
                        await guest.send_json(dict(seq=1, look=[1, 52]))
                        await observe(guest, lambda x: x["players"][anon]["ack"] == 1)
                        await ws.send_json(dict(seq=1, look=[7, 24]))
                        await observe(ws, lambda x: x["players"][player]["ack"] == 1)
                        move = (
                            "travel",
                            srv["session"],
                            "--player",
                            player,
                            "--from-shard",
                            0,
                            "--to",
                            1,
                            "--request",
                            "travel1",
                        )
                        self.assertFalse((await asyncio.to_thread(cli, *move))["replayed"])
                        await observe(ws, lambda x: x["zone"] == 1)

                        async def native(seq, **fields):
                            async with http.post(
                                url + "input?shard=0",
                                headers={"X-Haeon-Profile": "a" * 64},
                                json=dict(revision=srv["revision"], input=dict(seq=seq, **fields)),
                            ) as reply:
                                self.assertEqual(reply.status, 200)
                                state = await reply.json()
                                return state["players"][state["id"]]

                        await native(1, look=[3, 77])
                        old = (await asyncio.to_thread(cli, *server))["coordinator"]
                        for seq, side in [(2, "mirror"), (3, "primary")]:
                            current = (await asyncio.to_thread(cli, *server, "--switch"))["coordinator"]
                            self.assertEqual(current["pid"], old["standby_pid"])
                            self.assertEqual(current["reason"], "planned")
                            self.assertEqual(current["active"], side)
                            self.assertEqual(current["resumed"], 2)
                            self.assertEqual((await native(seq))["look"], [3, 77])
                            for sock, uid, look in [(ws, player, [7, 24]), (guest, anon, [1, 52])]:
                                await sock.send_json(dict(seq=seq))
                                frame = await observe(sock, lambda x: x["players"][uid]["ack"] == seq)
                                self.assertEqual(frame["zone"], 1)
                                self.assertEqual(frame["players"][uid]["look"], look)
                                self.assertNotIn("_link", json.dumps(frame))
                            self.assertTrue((await asyncio.to_thread(cli, *move))["replayed"])
                            old = current

                    finally:
                        for task in readers.values():
                            task.cancel()
                        await asyncio.gather(*readers.values(), return_exceptions=True)

            asyncio.run(run())
            self.assertTrue(cli(*server, "--checkpoint")["checkpoint"]["frames"][1])
        finally:
            cli(*server, "--stop")
        db = cli("storage", self.a, "--compare", self.b)
        self.assertTrue(db["comparison"]["equal"])
        self.assertEqual(db["profiles_by_shard"], [1, 1])
        self.assertEqual(db["transfers"], 1)

    def test_reject_unsafe_config(self):
        args = ("serve", self.game, "--players", 2)
        self.assertIn("requires", reject(*args, "--mirror", self.b))
        self.assertIn("divisor", reject(*args, "--idle-hz", 7))
        self.assertIn("mirror", reject(*args, "--store", self.a, "--profile-format", "pages"))
        self.assertIn("independent", reject(*args, "--store", self.a, "--mirror", self.a))
        self.assertIn("outside", reject(*args, "--store", self.a, "--mirror", self.game / "internal.db"))
        self.assertIn("failover", reject("loadtest", self.game, "--failover-round", 1))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("game", type=Path)
    p.add_argument("--workers", type=int, default=0)
    args = p.parse_args()
    Replicas.game = args.game.resolve()
    test_network.Multiplayer.workers = args.workers
    unittest.main(argv=[__file__], verbosity=2)
