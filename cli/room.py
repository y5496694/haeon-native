"""HTTP game files and a bounded WebSocket input channel to HaeonHost."""

import asyncio
import hashlib
import json
import math
import mimetypes
import re
import secrets
import sys
import time
from collections import deque
from pathlib import Path

import replication
from aiohttp import ClientSession, TCPConnector, web
from gateway import Gateways, controls, encode, merge
from spec import check, require
from storage import Store

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
BIN = Path(__file__).resolve().parents[1] / "bin"


def expand(before, packet):
    if "base" not in packet:
        return packet
    require(before and before["frame"] == packet.pop("base"), "Nonconsecutive shard update")
    bodies = before["bodies"].copy()
    for key in packet.pop("drop"):
        bodies.pop(key, None)
    for key, fields in packet.pop("changed").items():
        bodies[key] = {**bodies.get(key, {}), **fields}
    packet["world"] = {**before, **packet["world"], "bodies": bodies}
    return packet


class Authority:
    def __init__(self, root, limit, index, store, interest, hz):
        self.hz = hz
        self.index = index
        self.store = store
        self.interest = interest
        self.dirty = {}
        self.saving = {}
        self.latest = None
        self.sent = 0
        self.history = deque(maxlen=300)
        self.overruns = 0
        self.coalesced = 0
        self.last_frame = 0
        self.stopping = False
        self.root = root
        self.limit = limit
        self.users = {}
        self.count = 0
        self.proc = None
        self.ready = {}
        self.game = json.loads((root / "game.json").read_text(encoding="utf8"))

    async def start(self, job):
        saved = self.store.world(self.index) if self.store else None
        path = job / f"restore-{self.index}.json"
        if saved:
            path.write_text(saved, encoding="utf8")
        host = BIN / ("HaeonHost.exe" if sys.platform == "win32" else "HaeonHost")
        self.proc = await asyncio.create_subprocess_exec(
            str(host),
            str(self.root),
            *([str(path)] if saved else []),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            limit=8 * 1024 * 1024,
        )
        self.ready = json.loads(await asyncio.wait_for(self.proc.stdout.readline(), 45))
        require(self.ready.get("revision") == self.game["revision"], "Host failed to load game")

        if saved:
            path.unlink()

    def reserve(self, token, persistent):
        if len(self.users) >= self.limit:
            raise web.HTTPServiceUnavailable(text="Room full")
        ident = hashlib.sha256((self.game["revision"] + str(self.index) + token).encode()).hexdigest()[:24]
        if ident in self.users:
            raise web.HTTPConflict(text="Profile already present")
        saved = None
        if self.store and persistent:
            saved = self.dirty.get(ident) or self.saving.get(ident) or self.store.peer(self.index, ident)
        self.users[ident] = dict(
            input={"seq": 0}, last=0, ws=True, joined=False, restore=saved, persistent=persistent
        )
        return dict(
            id=ident, shard=self.index, revision=self.game["revision"], hz=self.hz, resumed=bool(saved)
        )

    async def native(self, token, persistent, doc):
        ident = hashlib.sha256((self.game["revision"] + str(self.index) + token).encode()).hexdigest()[:24]
        user = self.users.get(ident)
        if user is not None and user["ws"] is not None:
            raise web.HTTPConflict()
        try:
            if doc["revision"] != self.game["revision"]:
                raise web.HTTPConflict(text="Different game revision")
            msg = controls(doc["input"], user["input"]["seq"] if user else 0, self.game.get("bindings", {}))
        except (TypeError, ValueError, KeyError, OverflowError, RecursionError):
            raise web.HTTPBadRequest(text="Invalid controls")
        if user is not self.users.get(ident):
            raise web.HTTPConflict()
        if user is None:
            if len(self.users) >= self.limit:
                raise web.HTTPServiceUnavailable()
            saved = None
            if self.store and persistent:
                saved = (
                    self.dirty.get(ident) or self.saving.get(ident) or self.store.peer(self.index, ident)
                )
            user = dict(
                ws=None,
                grid=False,
                delta=False,
                packed=False,
                joined=True,
                restore=saved,
                persistent=persistent,
                resumed=bool(saved),
                reply=None,
            )
            self.users[ident] = user
        if user["reply"] is not None:
            raise web.HTTPConflict()
        reply = asyncio.get_running_loop().create_future()
        user.update(reply=reply, input=msg, last=asyncio.get_running_loop().time())
        try:
            return await asyncio.wait_for(reply, 6)
        except TimeoutError:
            raise web.HTTPServiceUnavailable()
        finally:
            user["reply"] = None

    def metrics(self):
        recent = list(self.history)
        edges = self.delivery.stats(self.index)
        stats = dict(
            shard=self.index,
            players=self.count,
            updates=self.sent,
            frame=self.last_frame,
            target_hz=self.hz,
            overruns=self.overruns,
            coalesced=sum(x.get("coalesced", 0) for x in edges),
            skipped_batches=self.coalesced,
            delivery=edges,
            window=len(recent),
        )
        if len(recent) > 1:
            duration = recent[-1][0] - recent[0][0]
            stats["tick_hz"] = round((len(recent) - 1) / max(1e-6, duration), 3)
            stats["simulation_hz"] = round((recent[-1][1] - recent[0][1]) / max(1e-6, duration), 3)
            for idx, name in enumerate(("input", "host", "unpack", "enqueue", "total"), 2):
                values = sorted(s[idx] for s in recent)
                stats[name + "_p95_ms"] = round(1000 * values[math.ceil(0.95 * len(values)) - 1], 3)
        return stats

    async def loop(self):
        clock = asyncio.get_running_loop().time
        deadline = clock()
        while not self.stopping:
            restores = {}
            tracked = set()
            now = clock()
            connections = {}
            participants = {}
            for k, u in list(self.users.items()):
                if u["ws"] is None and u["reply"] is None and now - u["last"] > 3:
                    self.users.pop(k, None)
                    continue
                if not u["joined"]:
                    continue
                msg = u["input"].copy()
                if now - u["last"] > 0.45:
                    msg = {"seq": msg["seq"]}
                if u["restore"]:
                    restores[k] = u["restore"]
                    u["restore"] = None
                if u["persistent"]:
                    tracked.add(k)
                connections[k] = u
                participants[k] = msg
                u["input"].update(use=False, jump=False, buttons=[])
            if participants or self.count:
                self.proc.stdin.write(
                    (
                        encode(
                            dict(
                                players=participants,
                                frames=60 // self.hz,
                                restore=restores,
                                persist=bool(self.store),
                                binary=True,
                                interest=self.interest,
                            )
                        )
                        + "\n"
                    ).encode()
                )
                submitted = clock()
                await self.proc.stdin.drain()
                line = await asyncio.wait_for(self.proc.stdout.readline(), 20)
                require(line and not line.startswith(b'{"error"'), "Simulation stopped")
                data = json.loads(line)
                n = data.pop("bytes")
                require(0 <= n <= 8388608, "Excessive host roster")
                raw = await asyncio.wait_for(self.proc.stdout.readexactly(n), 10)
                received = clock()
                roster = replication.Roster(
                    data, raw, len(participants), bool(self.store), self.interest > 0
                )
                checkpoint = data.pop("checkpoint", None)
                if self.store:
                    self.latest = {**data["world"], **checkpoint}
                    self.dirty.update((k, roster.checkpoint(k)) for k in tracked)
                self.sent += 1
                prepared = clock()
                for k in participants:
                    if self.users.get(k) is not connections[k]:
                        continue
                    user = self.users[k]
                    ws = user["ws"]
                    if ws is None:
                        pending = user["reply"]
                        if (
                            pending is not None
                            and not pending.done()
                            and roster.player(roster.index[k])["ack"] >= user["input"]["seq"]
                        ):
                            shown = roster.players(roster.visible[k])
                            pending.set_result(
                                encode(
                                    {
                                        **data,
                                        "id": k,
                                        "hz": self.hz,
                                        "players": shown,
                                        "resumed": user["resumed"],
                                    }
                                ).encode()
                            )
                        continue
                self.coalesced += self.delivery.publish(
                    self.index, data, roster, raw, len(participants), bool(self.store), self.interest > 0
                )
                done = clock()
                self.last_frame = data["world"]["frame"]
                if participants:
                    if not self.count:
                        self.history.clear()
                    if done - now > 1 / self.hz:
                        self.overruns += 1
                    self.history.append(
                        (
                            done,
                            self.last_frame,
                            submitted - now,
                            received - submitted,
                            prepared - received,
                            done - prepared,
                            done - now,
                        )
                    )
            self.count = len(participants)
            deadline = max(deadline + 1 / self.hz, clock() - 0.1)
            await asyncio.sleep(max(0, deadline - clock()))


class Hub:
    """All session ownership and simulation writes happen on one event loop."""

    def __init__(self, rooms):
        self.rooms = rooms

    async def reserve(self, shard, token, persistent):
        room = min(self.rooms, key=lambda r: len(r.users)) if shard is None else self.rooms[shard]
        return room.reserve(token, persistent)

    def join(self, shard, uid):
        self.rooms[shard].users[uid]["joined"] = True

    def input(self, shard, uid, event):
        u = self.rooms[shard].users[uid]
        u.update(input=merge(u["input"], event), last=asyncio.get_running_loop().time())

    def leave(self, shard, uid):
        self.rooms[shard].users.pop(uid, None)

    async def native(self, shard, *args):
        return await self.rooms[shard].native(*args)

    async def config(self):
        room = self.rooms[0]
        return dict(
            players=room.limit,
            hz=room.hz,
            online=sum(len(r.users) for r in self.rooms),
            revision=room.game["revision"],
            shards=[len(r.users) for r in self.rooms],
            persistent=bool(room.store),
            capacity=room.limit * len(self.rooms),
        )


async def run(job):
    cfg = json.loads((job / "config.json").read_text(encoding="utf8"))
    root = Path(cfg["root"])
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf8"))
    store = Store(cfg["store"], manifest["revision"], cfg["shards"]) if cfg["store"] else None
    rooms = [
        Authority(root, cfg["players"], i, store, cfg["interest"], cfg["hz"]) for i in range(cfg["shards"])
    ]
    room = rooms[0]

    delivery = Gateways(cfg, Hub(rooms))
    for r in rooms:
        r.delivery = delivery

    async def flush():
        if store is None:
            return
        records = []
        for r in rooms:
            if r.latest is not None:
                r.saving, r.dirty = r.dirty, {}
                records.append((r.index, r.latest, r.saving))
                r.latest = None
        if records:
            await asyncio.to_thread(store.commit, records)
        for r in rooms:
            r.saving = {}

    def publish():
        tmp = job / "metrics.tmp"
        tmp.write_text(
            encode(dict(timestamp=time.time(), shards=[r.metrics() for r in rooms])), encoding="utf8"
        )
        try:
            tmp.replace(job / "metrics.json")
        except PermissionError:
            pass  # A Windows reader can momentarily hold the prior snapshot open.

    tasks = []
    try:
        if room.limit:
            await asyncio.gather(*(r.start(job) for r in rooms))
            tasks = [asyncio.create_task(r.loop()) for r in rooms]
        host, port = await delivery.start()
        tmp = job / "ready.tmp"
        tmp.write_text(
            encode(
                dict(
                    url=f"http://{host}:{port}/",
                    players=room.limit,
                    hz=room.hz,
                    session=job.name,
                    workers=cfg.get("workers", 0),
                    shards=len(rooms),
                    capacity=room.limit * len(rooms),
                    persistent=bool(store),
                )
            ),
            encoding="utf8",
        )
        tmp.replace(job / "ready.json")
        tick = 0
        while not (job / "stop").exists():
            delivery.check()
            for task in tasks:
                if task.done():
                    await task
            await asyncio.sleep(0.1)
            tick += 1
            if tick % 10 == 0:
                publish()
                await flush()
    finally:
        for r in rooms:
            r.stopping = True
        await asyncio.gather(*tasks, return_exceptions=True)
        publish()
        try:
            await flush()
        finally:
            if store:
                store.close()
            await delivery.close()
            for r in rooms:
                if r.proc and r.proc.returncode is None:
                    r.proc.stdin.close()
                    try:
                        await asyncio.wait_for(r.proc.wait(), 3)
                    except TimeoutError:
                        r.proc.terminate()


async def test_room(url, count, samples, shards=1, interest=0, signal=None, tokens=None, turn_every=0):
    """Measure only our disposable local service. Wait for every input acknowledgment."""
    import statistics
    import time
    from contextlib import AsyncExitStack

    require(
        2 <= count <= 2048 and shards <= count <= replication.LIMIT * shards and 10 <= samples <= 1200,
        "Use 2..2048 participants, up to 512 per shard and 10..1200 updates",
    )
    async with ClientSession(connector=TCPConnector(limit=0)) as client, AsyncExitStack() as cleanup:
        sockets = []
        keys = []

        async def connect(j):
            ws = await cleanup.enter_async_context(
                client.ws_connect(
                    url + "room?shard=" + str(j % shards),
                    protocols=[replication.PROTOCOL] + (["session." + tokens[j]] if tokens else []),
                    max_msg_size=8388608,
                )
            )
            return ws, (await ws.receive_json(timeout=12))["id"]

        for start in range(0, count, 48):
            for ws, key in await asyncio.gather(
                *(connect(j) for j in range(start, min(count, start + 48)))
            ):
                sockets.append(ws)
                keys.append(key)

        # Peers on one shard receive identical bytes. Decode each distinct snapshot once
        # while still reading and checking every connection's individual acknowledgment.
        from functools import lru_cache

        @lru_cache(maxsize=64)
        def common(block):
            return json.loads(replication.inflate(block, 8388608))

        @lru_cache(maxsize=128)
        def decoded(raw):
            block, players = replication.split(raw)
            return common(block), players

        heads = {}
        witnessed = set()

        async def target(ws, player, seq, expected, index):
            ident = bytes.fromhex(player)
            for _ in range(250):
                msg = await ws.receive_bytes(timeout=12)
                obj, players = decoded(msg)
                base = obj.get("base")
                require(base is None or heads.get(player) == base, "Missing delta")
                frame = obj["world"].get("frame", base)
                heads[player] = frame
                if 1 < seq <= samples:
                    observed[index] += 1
                if signal and obj["world"].get("state", {}).get(signal[1]) == signal[2]:
                    witnessed.add(player)
                # Read the local record directly. Unrelated client rows do not need parsing.
                off = players.find(ident)
                while off >= 0 and off % replication.PLAYER.size:
                    off = players.find(ident, off + 1)
                require(off >= 0, "Missing local player")
                count = len(players) // replication.PLAYER.size
                if int.from_bytes(players[off + 12 : off + 16], "little") >= seq:
                    require(
                        0 < count <= expected if interest else count == expected,
                        "Client disconnected",
                    )
                    if seq == 1:
                        first[index] = time.perf_counter()
                    if seq == samples:
                        last[index] = time.perf_counter()
                    return frame, len(msg), count
            raise ValueError("No acknowledgment")

        visible = []
        # Exclude queued traffic during connection setup. Each peer has
        # its own measurement interval from the first ACK to the final ACK.
        observed = [0] * count
        first = [0.0] * count
        last = [0.0] * count
        costs = []
        sizes = []
        begin = time.perf_counter()
        for seq in range(1, samples + 1):
            start = time.perf_counter()
            reverse = turn_every and ((seq - 1) // turn_every) % 2
            for i, ws in enumerate(sockets):
                await ws.send_json(
                    dict(
                        seq=seq,
                        move=[0, -0.2 if reverse else 0.2],
                        look=[0, (i * 360 / count) % 360],
                        buttons=[signal[0]] if signal and i < shards and seq == 1 else [],
                    )
                )
            reports = await asyncio.gather(
                *(
                    target(w, k, seq, count // shards + int(j % shards < count % shards), j)
                    for j, (w, k) in enumerate(zip(sockets, keys))
                )
            )
            sizes.extend(b for _, b, _ in reports)
            visible.extend(n for _, _, n in reports)
            costs.append(1000 * (time.perf_counter() - start))
        seconds = time.perf_counter() - begin
        rates = [n / max(1.0e-6, b - a) for n, a, b in zip(observed, first, last)]
        if tokens:
            # Let character inertia decay before the shutdown. Do not count these checks as timed rounds.
            for seq in range(samples + 1, samples + 9):
                for ws in sockets:
                    await ws.send_json(dict(seq=seq, move=[0, 0]))
                await asyncio.gather(
                    *(
                        target(ws, uid, seq, count // shards + int(j % shards < count % shards), j)
                        for j, (ws, uid) in enumerate(zip(sockets, keys))
                    )
                )
        if signal:
            require(len(witnessed) == count, "Not all clients observed the shared state")
        return dict(
            clients=count,
            connections_by_shard=[len(sockets[j::shards]) for j in range(shards)],
            confirmations_by_shard=[
                sum(uid in witnessed for uid in keys[j::shards]) for j in range(shards)
            ],
            mean_visible=round(statistics.mean(visible), 2),
            interest=interest,
            state_witnesses=len(witnessed),
            shards=shards,
            decoded_snapshots=decoded.cache_info().misses,
            received=sum(observed),
            client_hz=round(statistics.mean(rates), 3),
            slowest_hz=round(min(rates), 3),
            rounds=samples,
            turn_every=turn_every,
            elapsed=seconds,
            ack_hz=round(samples / seconds, 3),
            p95_round_ms=round(sorted(costs)[math.ceil(samples * 0.95) - 1], 3),
            mean_snapshot_bytes=round(statistics.mean(sizes)),
            acknowledgments=count * samples,
        )


async def check_reconnect(url, store, tokens, shards, signal, samples):
    """Compare the live post-restart packets with the persisted row for each private profile."""
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(Path(store).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        require(db.execute("PRAGMA quick_check").fetchone() == ("ok",), "Damaged store")
        revision = db.execute("SELECT revision FROM meta WHERE id=1").fetchone()[0]
        peers = {
            (k, uid): json.loads(data) for k, uid, data in db.execute("SELECT shard,uid,state FROM peers")
        }
        frames = dict(db.execute("SELECT shard,frame FROM worlds"))
    require(len(peers) == len(tokens) and len(frames) == shards, "Incomplete player checkpoint")
    async with ClientSession(connector=TCPConnector(limit=48)) as http:

        async def restore(j, token):
            shard = j % shards
            uid = hashlib.sha256((revision + str(shard) + token).encode()).hexdigest()[:24]
            saved = peers[shard, uid]
            require(saved["ack"] >= samples + 8, "Stale player checkpoint")
            async with http.ws_connect(
                url + "room?shard=" + str(shard),
                protocols=[replication.PROTOCOL, "session." + token],
                max_msg_size=8388608,
            ) as ws:
                hello = await ws.receive_json(timeout=12)
                require(
                    hello["resumed"] and hello["id"] == uid and hello["shard"] == shard,
                    "Profile was not restored",
                )
                packet = replication.decode(await ws.receive_bytes(timeout=12))
                world = packet["world"]
                require("base" not in packet and world["frame"] >= frames[shard], "World rolled back")
                if signal:
                    require(world["state"][signal[1]] == signal[2], "Shared state was not restored")
                live = packet["players"][uid]
                require(
                    math.dist(live["look"], saved["look"]) < 0.001,
                    f"View direction changed before first response. Saved position {saved['at']}, velocity {saved['velocity']}, received position {live['at']}. Check respawn bounds or use --turn-every on finite levels.",
                )
                return math.dist(live["at"], saved["at"])

        # Bound the reconnect burst separately from the previous simultaneous load test.
        distances = []
        for start in range(0, len(tokens), 32):
            distances.extend(
                await asyncio.gather(
                    *(restore(j, tokens[j]) for j in range(start, min(start + 32, len(tokens))))
                )
            )
        return dict(
            profiles=len(distances),
            worlds=len(frames),
            within_cm=sum(d <= 0.01 for d in distances),
            max_displacement=round(max(distances), 6),
            shared_state_checked=bool(signal),
        )


async def join(url, ops, profile=None, shard=0):
    protocols = [replication.PROTOCOL, "haeon.pack.v1"]
    require(0 <= shard < 128, "Unknown shard")
    if profile:
        path = Path(profile).resolve()
        path.parent.mkdir(exist_ok=True, parents=True)
        if not path.exists():
            path.touch(mode=0o600, exist_ok=False)
            path.write_text(secrets.token_hex(32), encoding="ascii")
        token = path.read_text(encoding="ascii").strip()
        require(re.fullmatch("[a-f0-9]{64}", token), "Invalid private profile")
        protocols.append("session." + token)
    check(ops, "ops")
    require(
        all(op["op"] in ("step", "state", "assert") for op in ops),
        "Remote clients accept step/state/assert only",
    )
    async with ClientSession() as client:
        async with client.ws_connect(
            url.rstrip("/") + "/room?shard=" + str(shard),
            protocols=protocols,
            max_msg_size=8388608,
            timeout=10,
        ) as ws:
            hello = await ws.receive_json(timeout=10)
            ident = hello["id"]
            seq = 0
            history = []

            previous = None

            async def receive():
                nonlocal previous
                raw = await ws.receive_bytes(timeout=10)
                msg = expand(
                    previous,
                    replication.decode(raw)
                    if ws.protocol == replication.PROTOCOL
                    else json.loads(replication.inflate(raw, 8388608)),
                )
                previous = msg["world"]
                return dict(**msg, self=msg["players"][ident])

            last = await receive()
            for op in ops:
                if op["op"] == "state":
                    history.append(last)
                elif op["op"] == "assert":
                    for field, want in op["check"].items():
                        target = last
                        for item in field.split("."):
                            target = target[int(item)] if isinstance(target, list) else target[item]
                        if isinstance(want, dict):
                            require(abs(target - want["near"]) <= want.get("tolerance", 0.01), field)
                        else:
                            require(target == want, field)
                else:
                    for i in range(0, op.get("frames", 1), 60 // hello["hz"]):
                        seq += 1
                        msg = {
                            k: v
                            for k, v in op.items()
                            if k not in ("op", "frames") and (not i or k not in ("buttons", "jump", "use"))
                        }
                        await ws.send_json(dict(msg, seq=seq))
                        while last["self"]["ack"] < seq:
                            last = await receive()
            return dict(id=ident, results=history, resumed=hello["resumed"], shard=hello["shard"], **last)


if __name__ == "__main__":
    job = Path(sys.argv[1])
    try:
        asyncio.run(run(job))
    finally:
        (job / "closed").touch()
