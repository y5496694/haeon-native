"""Move a whole party between two independently running Haeon nodes with live WebSockets."""

import argparse
import asyncio
import json
import math
import secrets
import sys
import tempfile
import time
from contextlib import ExitStack
from functools import lru_cache
from pathlib import Path

from aiohttp import ClientSession, TCPConnector
from test_network import BASE, Multiplayer, cli
from test_roaming import reject

sys.path.insert(0, str(BASE / "cli"))
import replication


async def run(folder, server, count):
    @lru_cache(maxsize=128)
    def common(raw):
        doc = json.loads(replication.inflate(raw, 8388608))
        assert "checkpoint" not in doc
        return doc

    async with ClientSession(connector=TCPConnector(limit=0)) as session:
        sockets = []
        readers = []
        ids = []
        before = {}
        after = {}
        resumed = set()
        times = []
        barrier = asyncio.Event()
        errors = []
        start = 0

        async def consume(ws, uid):
            previous = None
            crossed = False
            verified = False
            try:
                while True:
                    raw = await ws.receive_bytes(timeout=15)
                    packed, roster = replication.split(raw)
                    state = common(packed)
                    if "base" in state:
                        assert previous == state["base"], "Delta chain broke"
                    previous = state["world"].get("frame", state.get("base"))
                    data = next(
                        row for row in replication.PLAYER.iter_unpack(roster) if row[0].hex() == uid
                    )
                    if state["zone"] == 0:
                        assert not crossed
                        if data[1] == 1:
                            before[uid] = data[2:7]
                            if len(before) == count:
                                barrier.set()
                    elif not crossed:
                        assert uid in before and data[1] == 1 and "base" not in state
                        crossed = True
                        times.append(time.perf_counter() - start)
                        await ws.send_json(dict(seq=2))
                    elif data[1] == 3:
                        assert uid in after and after[uid][3:] == data[5:7]
                        if not verified:
                            verified = True
                            resumed.add(uid)
                            if len(resumed) == count:
                                barrier.set()
                    elif data[1] == 2 and uid not in after:
                        after[uid] = data[2:7]
                        if len(after) == count:
                            barrier.set()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                errors.append(exc)
                barrier.set()

        async def connect(i):
            socket = await session.ws_connect(
                server["url"] + "room?shard=0",
                protocols=[replication.PROTOCOL, "session." + secrets.token_hex(32)],
                max_msg_size=8388608,
            )
            hello = await socket.receive_json()
            assert hello["shard"] == 0 and not hello["resumed"]
            sockets.append(socket)
            uid = hello["id"]
            ids.append(uid)
            readers.append(asyncio.create_task(consume(socket, uid)))
            await socket.send_json(dict(seq=1, look=[6, i % 150]))

        async def gather_all(target):
            async with asyncio.timeout(25):
                while len(target) < count:
                    if errors:
                        raise errors[0]
                    barrier.clear()
                    await barrier.wait()
            if errors:
                raise errors[0]

        try:
            for i in range(0, count, 32):
                await asyncio.gather(*(connect(j) for j in range(i, min(count, i + 32))))
            await gather_all(before)
            travel = ("travel", server["session"])
            listing = await asyncio.to_thread(cli, *travel, "--list")
            assert listing["worlds"][0]["players"] == sorted(ids)
            path = folder / "party.json"
            path.write_text(json.dumps(ids[:-1] + ["0" * 24]))
            op = (*travel, "--from-shard", 0, "--to", 1, "--party", "@" + str(path), "--request", "cross")
            assert "source world" in await asyncio.to_thread(reject, *op)
            assert (await asyncio.to_thread(cli, *travel, "--list"))["worlds"][0]["players"] == sorted(
                ids
            ) and not after
            path.write_text(json.dumps(ids))
            start = time.perf_counter()
            receipt = await asyncio.to_thread(cli, *op)
            assert receipt["members"] == ids and not receipt["replayed"]
            await gather_all(after)
            takeover = None
            if server.get("mirrored"):
                takeover = (await asyncio.to_thread(cli, "server", server["session"], "--switch"))[
                    "coordinator"
                ]
                assert takeover["resumed"] == count and takeover["reason"] == "planned"
                await asyncio.gather(*(ws.send_json(dict(seq=3)) for ws in sockets))
                await gather_all(resumed)
                assert len(resumed) == count
            assert (await asyncio.to_thread(cli, *op))["replayed"]
            listing = await asyncio.to_thread(cli, *travel, "--list")
            assert not listing["worlds"][0]["players"] and listing["worlds"][1]["players"] == sorted(ids)
            assert len(after) == count == len(before) == len(times) and not errors
            assert all(before[k][3:] == after[k][3:] for k in ids)
            distance = max(math.dist(before[k][:3], after[k][:3]) for k in ids)
            assert distance < 0.01, distance
            return dict(
                connected=count,
                source=0,
                destination=1,
                confirmed=len(after),
                max_displacement=distance,
                p95_switch_ms=round(sorted(times)[math.ceil(0.95 * count) - 1] * 1000, 3),
                max_switch_ms=round(max(times) * 1000, 3),
                same_socket=True,
                coordinator=takeover,
                confirmed_after_switch=len(resumed),
                receipt_replayed=True,
            )
        finally:
            for reader in readers:
                reader.cancel()
            await asyncio.gather(*readers, return_exceptions=True)
            await asyncio.gather(*(s.close() for s in sockets), return_exceptions=True)


def main(args):
    game = args.game.resolve()
    Multiplayer.workers = args.workers
    with tempfile.TemporaryDirectory(dir=game.parent) as tmp:
        root = Path(tmp)
        db = root / "party.db"
        pool = root / "nodes.json"
        with ExitStack() as cleanup:
            rows = []
            for name in ("first.key", "second.key"):
                node = cli("node", game, "--key", root / name)
                cleanup.callback(cli, "server", node["session"], "--stop")
                rows.append(dict(url=node["url"], key=name))
            pool.write_text(json.dumps(rows))
            server = cli(
                "serve",
                game,
                "--shards",
                2,
                "--players",
                args.clients,
                "--nodes",
                pool,
                "--roaming",
                "--store",
                db,
                *(("--mirror", root / "copy.db") if args.mirror else ()),
                "--interest",
                3,
                "--hz",
                10,
            )
            try:
                results = asyncio.run(run(root, server, args.clients))
            finally:
                metrics = cli("server", server["session"], "--stop")["metrics"]
        storage = cli("storage", db, *(("--compare", root / "copy.db") if args.mirror else ()))
        if args.mirror:
            assert storage["comparison"]["equal"]
            results["comparison"] = storage["comparison"]
        assert storage["profiles_by_shard"] == [0, args.clients] and storage["transfers"] == 1
        assert [s["node"] for s in metrics["shards"]] == [0, 1]
        print(
            json.dumps(
                dict(
                    **results,
                    profiles_by_shard=storage["profiles_by_shard"],
                    requests=storage["transfers"],
                    workers=args.workers,
                    realm=metrics["realm"],
                )
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("game", type=Path)
    parser.add_argument("--mirror", action="store_true")
    parser.add_argument("--clients", type=int, default=12)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    assert 2 <= args.clients <= 512
    main(args)
