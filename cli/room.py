"""HTTP game files and a bounded WebSocket input channel to HaeonHost."""

import asyncio
import hashlib
import json
import math
import mimetypes
import os
import re
import secrets
import sys
import time
from collections import deque
from pathlib import Path

import replication
from aiohttp import ClientSession, TCPConnector, web
from gateway import Gateways, controls, encode, merge
from hosting import Simulation
from nodes import RemoteSimulation
from playerpage import PlayerPage
from roaming import Realm, profile_id
from spec import check, require
from storage import Store

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")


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
    def __init__(self, root, limit, index, store, interest, hz, cfg):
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
        self.game = json.loads((root / "game.json").read_text(encoding="utf8"))
        self.durability = cfg.get("durability", "periodic") if store else "memory"
        self.commit_before_send = self.durability in ("sync", "wal")
        self.idle_hz = cfg.get("idle_hz") or hz
        self.body_precision = cfg.get("body_precision")
        self.mirrored = bool(cfg.get("mirror"))
        self.paged = bool(store and store.paged)
        self.delegated = bool(self.mirrored or cfg.get("workers"))
        self.phase = index / (hz * cfg.get("shards", 1)) if self.paged else 0
        self.failover_stage = cfg.get("failover_stage", "after")
        self.failover_round = cfg.get("failover_round", 0) if index == 0 and self.mirrored else 0
        self.realm = None
        self.tick_lock = asyncio.Lock()
        nodes = cfg.get("nodes")
        self.sim = (RemoteSimulation if nodes else Simulation)(
            root,
            index,
            self.game["revision"],
            cfg.get("restarts", 3),
            cfg.get("fault_round", 0) if index == 0 else 0,
            **({"nodes": nodes} if nodes else {}),
        )
        self.retain = bool(self.store or self.sim.limit)
        self.durable_frame = None
        self.commits = 0

    async def start(self, job):
        saved = self.store.world(self.index) if self.store else None
        await self.sim.start(job, saved)
        if saved:
            self.last_frame = self.durable_frame = self.sim.save["frame"]

    def saved(self, frame):
        self.durable_frame = frame
        self.commits += 1

    def reserve(self, token, persistent, link=None):
        if len(self.users) >= self.limit:
            raise web.HTTPServiceUnavailable(text="Room full")
        ident = (
            profile_id(self.game["revision"], token)
            if self.realm
            else hashlib.sha256((self.game["revision"] + str(self.index) + token).encode()).hexdigest()[:24]
        )
        if ident in self.users:
            raise web.HTTPConflict(text="Profile already present")
        saved = None
        if self.store and persistent:
            saved = self.dirty.get(ident) or self.saving.get(ident) or self.store.peer(self.index, ident)
        self.users[ident] = dict(
            input={"seq": 0}, last=0, ws=True, joined=False, restore=saved, persistent=persistent, link=link
        )
        return dict(
            id=ident, shard=self.index, revision=self.game["revision"], hz=self.hz, resumed=bool(saved)
        )

    async def native(self, token, persistent, doc, link=None):
        ident = (
            profile_id(self.game["revision"], token)
            if self.realm
            else hashlib.sha256((self.game["revision"] + str(self.index) + token).encode()).hexdigest()[:24]
        )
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
            if self.mirrored and not persistent:
                # Temporary HTTP sessions can only resume inside this supervisor lifetime.
                saved = self.store.temporary(self.index, ident)
                if saved and saved.get("_link", "").split(".")[0] != link.split(".")[0]:
                    saved = None
            if link and saved and saved.get("_link") == link and saved["ack"] == msg["seq"]:
                msg = {"seq": saved["ack"]}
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
        user.update(reply=reply, link=link, input=msg, last=asyncio.get_running_loop().time())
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
            body_precision=self.body_precision,
            idle_hz=self.idle_hz,
            overruns=self.overruns,
            coalesced=sum(x.get("coalesced", 0) for x in edges),
            skipped_batches=self.coalesced,
            delivery=edges,
            window=len(recent),
            durability=self.durability,
            durable_frame=self.durable_frame,
            commits=self.commits,
            **self.sim.metrics(),
        )
        if len(recent) > 1:
            duration = recent[-1][0] - recent[0][0]
            stats["tick_hz"] = round((len(recent) - 1) / max(1e-6, duration), 3)
            stats["simulation_hz"] = round((recent[-1][1] - recent[0][1]) / max(1e-6, duration), 3)
            for idx, name in enumerate(("input", "host", "unpack", "commit", "enqueue", "total"), 2):
                values = sorted(s[idx] for s in recent)
                stats[name + "_p95_ms"] = round(1000 * values[math.ceil(0.95 * len(values)) - 1], 3)
        return stats

    async def loop(self):
        clock = asyncio.get_running_loop().time
        # Stagger the worlds that share a writer and an IPC channel.
        deadline = clock() + self.phase
        if self.phase:
            await asyncio.sleep(self.phase)
        while not self.stopping:
            async with self.tick_lock:
                await self.advance(clock)
            deadline = max(deadline + 1 / self.hz, clock() - 0.1)
            await asyncio.sleep(max(0, deadline - clock()))

    async def advance(self, clock):
        restores = {}
        tracked = set()
        now = clock()
        connections = {}
        participants = {}
        links = {}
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
            links[k] = u.get("link")
            connections[k] = u
            participants[k] = msg
            u["input"].update(use=False, jump=False, buttons=[])
        if participants or self.count or (isinstance(self.sim, RemoteSimulation) and not self.sim.alive()):
            command = dict(
                players=participants,
                frames=60 // self.hz,
                restore=restores,
                persist=self.retain,
                binary=True,
                interest=self.interest,
            )
            submitted = clock()
            data, raw = await self.sim.advance(command, connections)
            received = clock()
            # Socket workers parse visibility for their own subscribers. Native
            # requests are answered here and still need the original index lists.
            native = {k for k, u in connections.items() if u["ws"] is None} if self.delegated else None
            roster = replication.Roster(
                data, raw, len(participants), self.retain, self.interest > 0, native
            )
            private = data.pop("checkpoint", None)
            if self.retain:
                self.sim.remember(data["world"], private, roster, connections)
            if self.store:
                self.latest = self.sim.save
                if self.paged:
                    page = PlayerPage(roster, links, tracked)
                elif self.mirrored:
                    temporary = {}
                    for k in participants:
                        table = self.dirty if k in tracked else temporary
                        table[k] = dict(roster.checkpoint(k), _link=links[k])
                else:
                    self.dirty.update((k, roster.checkpoint(k)) for k in tracked)
            prepared = clock()
            # No socket sees this frame until the world and persistent profiles have
            # been committed in the same transaction when synchronous mode is enabled.
            if self.commit_before_send:
                record = (self.index, self.latest, page if self.paged else self.dirty)
                if self.mirrored and not self.paged:
                    record = (*record, temporary)
                # Only the disposable loopback loadtest can set this trigger.
                crash = self.failover_round and any(
                    m["seq"] >= self.failover_round for m in participants.values()
                )
                if crash and self.failover_stage == "before":
                    os._exit(87)
                await self.store.save(
                    [record],
                    first_only=bool(crash and self.failover_stage == "between"),
                )
                if crash:
                    os._exit(87)
                self.saved(self.latest["frame"])
                self.dirty = {}
                self.latest = None
            committed = clock()
            if self.realm:
                data["zone"] = self.index
                self.realm.observe(self, roster, tracked)
            data = replication.body_snapshot(data, self.body_precision)
            self.sent += 1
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
                self.index, data, roster, raw, len(participants), self.retain, self.interest > 0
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
                        committed - prepared,
                        done - committed,
                        done - now,
                    )
                )
        self.count = len(participants)


class Hub:
    """All session ownership and simulation writes happen on one event loop."""

    def __init__(self, rooms):
        self.rooms = rooms
        self.realm = rooms[0].realm

    def resolve(self, shard, uid):
        room = self.rooms[shard]
        if self.realm and uid not in room.users:
            return self.realm.active(uid) or room
        return room

    async def reserve(self, shard, token, persistent, link=None):
        room = min(self.rooms, key=lambda r: len(r.users)) if shard is None else self.rooms[shard]
        if self.realm:
            async with self.realm.moves:
                uid = profile_id(room.game["revision"], token)
                selected = self.realm.route(uid, room)
                async with selected.tick_lock:
                    return selected.reserve(token, persistent, link)
        return room.reserve(token, persistent, link)

    def join(self, shard, uid):
        self.resolve(shard, uid).users[uid]["joined"] = True

    def input(self, shard, uid, event):
        u = self.resolve(shard, uid).users[uid]
        u.update(input=merge(u["input"], event), last=asyncio.get_running_loop().time())

    def leave(self, shard, uid):
        self.resolve(shard, uid).users.pop(uid, None)

    async def native(self, shard, *args):
        room = self.rooms[shard]
        if self.realm:
            async with self.realm.moves:
                room = self.realm.route(profile_id(room.game["revision"], args[0]), room)
        return await room.native(*args)

    async def config(self):
        room = self.rooms[0]
        return dict(
            players=room.limit,
            hz=room.hz,
            online=sum(len(r.users) for r in self.rooms),
            revision=room.game["revision"],
            shards=[len(r.users) for r in self.rooms],
            persistent=bool(room.store),
            roaming=bool(room.realm),
            capacity=room.limit * len(self.rooms),
        )


async def run(job, cfg=None, transport=None):
    cfg = cfg or json.loads((job / "config.json").read_text(encoding="utf8"))
    root = Path(cfg["root"])
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf8"))
    store = (
        Store(
            cfg["store"],
            manifest["revision"],
            cfg["shards"],
            cfg.get("durability", "periodic"),
            cfg.get("roaming", False),
            cfg.get("mirror"),
            cfg.get("profile_format", "pages" if cfg.get("mirror") else "rows"),
        )
        if cfg["store"]
        else None
    )
    rooms = [
        Authority(root, cfg["players"], i, store, cfg["interest"], cfg["hz"], cfg)
        for i in range(cfg["shards"])
    ]
    room = rooms[0]

    realm = Realm(rooms, store, cfg.get("portals", [])) if cfg.get("roaming") else None
    for r in rooms:
        r.realm = realm
    delivery = transport or Gateways(cfg, Hub(rooms))
    for r in rooms:
        r.delivery = delivery

    async def flush():
        if store is None:
            return
        records = []
        for r in rooms:
            if not r.commit_before_send and r.latest is not None:
                r.saving, r.dirty = r.dirty, {}
                records.append((r.index, r.latest, r.saving))
                r.latest = None
        if records:
            try:
                await store.save(records)
            except Exception:
                for idx, world, peers in records:
                    r = rooms[idx]
                    if r.latest is None:
                        r.latest = world
                    r.dirty = {**peers, **r.dirty}
                raise
            for idx, world, _ in records:
                rooms[idx].saved(world["frame"])
        for r in rooms:
            r.saving = {}

    def publish():
        tmp = job / "metrics.tmp"
        tmp.write_text(
            encode(
                dict(
                    timestamp=time.time(),
                    storage=store.metrics() if store else None,
                    shards=[r.metrics() for r in rooms],
                    realm=realm.stats() if realm else None,
                )
            ),
            encoding="utf8",
        )
        try:
            tmp.replace(job / "metrics.json")
        except PermissionError:
            pass  # A Windows reader can momentarily hold the prior snapshot open.

    tasks = []
    try:
        if room.limit:
            await asyncio.gather(*(r.start(job) for r in rooms))
        info = dict(
            roaming=bool(realm),
            revision=manifest["revision"],
            nodes=len(cfg.get("nodes", [])),
            players=room.limit,
            hz=room.hz,
            session=job.name,
            workers=cfg.get("workers", 0),
            shards=len(rooms),
            capacity=room.limit * len(rooms),
            persistent=bool(store),
            durability=cfg.get("durability", "periodic") if store else "memory",
            restarts=cfg.get("restarts", 3),
            mirrored=bool(transport),
            body_precision=room.body_precision,
            idle_hz=room.idle_hz,
            profile_format=cfg.get("profile_format", "pages" if transport else "rows") if store else None,
        )
        if transport:
            await transport.activate(Hub(rooms), info)
        else:
            host, port = await delivery.start()
            tmp = job / "ready.tmp"
            tmp.write_text(encode(dict(info, url=f"http://{host}:{port}/")), encoding="utf8")
            tmp.replace(job / "ready.json")
        tasks = [asyncio.create_task(r.loop()) for r in rooms if r.limit]
        tick = 0
        while not (job / "stop").exists() and not (transport and (job / "retire").exists()):
            delivery.check()
            for task in tasks:
                if task.done():
                    await task
            await asyncio.sleep(0.1)
            tick += 1
            if realm:
                await realm.requests(job)
            pending = list(job.glob("checkpoint-*.request")) if store else []
            if tick % 10 == 0 or pending:
                await flush()
                if store:
                    await store.checkpoint()
                publish()
                for request in pending:
                    reply = request.with_suffix(".tmp")
                    reply.write_text(encode(dict(frames=[r.durable_frame for r in rooms])), encoding="utf8")
                    reply.replace(request.with_suffix(".reply"))
                    request.unlink(missing_ok=True)
    finally:
        for r in rooms:
            r.stopping = True
        await asyncio.gather(*tasks, return_exceptions=True)
        if realm:
            await asyncio.gather(*list(realm.jobs.values()), return_exceptions=True)
        try:
            await flush()
            if store and store.paged and (job / "stop").exists():
                await asyncio.to_thread(store.materialize)
            publish()
        finally:
            if store:
                store.close()
            await delivery.close()
            await asyncio.gather(*(r.sim.close() for r in rooms))


async def test_room(
    url, count, samples, shards=1, interest=0, signal=None, tokens=None, turn_every=0, lane=None
):
    """Measure only our disposable local service. Wait for every input acknowledgment."""
    import statistics
    import time
    from contextlib import AsyncExitStack

    require(
        2 <= count <= 2048 and shards <= count <= replication.LIMIT * shards and 10 <= samples <= 1200,
        "Use 2..2048 participants, up to 512 per shard and 10..1200 updates",
    )
    async with (
        ClientSession(connector=TCPConnector(limit=0)) as client,
        AsyncExitStack() as connections,
        AsyncExitStack() as cleanup,
    ):
        sockets = []
        keys = []

        async def connect(j):
            ws = await connections.enter_async_context(
                client.ws_connect(
                    url + "room?shard=" + str(lane if lane is not None else j % shards),
                    protocols=[replication.PROTOCOL] + (["session." + tokens[j]] if tokens else []),
                    max_msg_size=8388608,
                )
            )
            return ws, (await ws.receive_json(timeout=12))["id"]

        # Peers may share part or all of the payload. Decode each distinct snapshot once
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

        async def listen(ws, player, index):
            nonlocal confirmed
            expected = count // shards + int(index % shards < count % shards)
            acknowledged = 0
            final = samples + 8 if tokens else samples
            ident = bytes.fromhex(player)
            while acknowledged < final:
                msg = await ws.receive_bytes(timeout=12)
                obj, players = decoded(msg)
                base = obj.get("base")
                require(base is None or heads.get(player) == base, "Missing delta")
                frame = obj["world"].get("frame", base)
                heads[player] = frame
                if signal and obj["world"].get("state", {}).get(signal[1]) == signal[2]:
                    witnessed.add(player)
                # Read the local record directly. Unrelated client rows do not need parsing.
                off = players.find(ident)
                while off >= 0 and off % replication.PLAYER.size:
                    off = players.find(ident, off + 1)
                require(off >= 0, "Missing local player")
                count_visible = len(players) // replication.PLAYER.size
                if 0 < acknowledged < samples:
                    observed[index] += 1
                ack = int.from_bytes(players[off + 12 : off + 16], "little")
                if ack == acknowledged:
                    continue
                require(ack == acknowledged + 1 and ack == waiting, "Unexpected acknowledgment")
                require(
                    0 < count_visible <= expected if interest else count_visible == expected,
                    "Client disconnected",
                )
                acknowledged = ack
                if ack == 1:
                    first[index] = time.perf_counter()
                if ack == samples:
                    last[index] = time.perf_counter()
                if ack <= samples:
                    sizes.append(len(msg))
                    visible.append(count_visible)
                confirmed += 1
                if confirmed == count:
                    complete.set()

        # Keep reading during the connection ramp and while slower peers catch
        # up. Waiting until everyone has joined can exhaust the first sockets.
        readers = []
        failures = []
        complete = asyncio.Event()
        waiting = confirmed = 0

        def finished(task):
            if not task.cancelled() and (exc := task.exception()) is not None:
                failures.append(exc)
                complete.set()

        async def stop_readers():
            for task in readers:
                task.cancel()
            await asyncio.gather(*readers, return_exceptions=True)
            await asyncio.gather(*(ws.close() for ws in sockets), return_exceptions=True)

        async def await_round():
            if failures:
                raise failures[0]
            await asyncio.wait_for(complete.wait(), timeout=30)
            if failures:
                raise failures[0]
            require(confirmed == count, "Incomplete acknowledgment round")

        visible = []
        # Exclude queued traffic during connection setup. Each peer has
        # its own measurement interval from the first ACK to the final ACK.
        observed = [0] * count
        first = [0.0] * count
        last = [0.0] * count
        costs = []
        sizes = []
        cleanup.push_async_callback(stop_readers)
        for start in range(0, count, 48):
            if failures:
                raise failures[0]
            for ws, key in await asyncio.gather(
                *(connect(j) for j in range(start, min(count, start + 48)))
            ):
                task = asyncio.create_task(listen(ws, key, len(sockets)))
                task.add_done_callback(finished)
                readers.append(task)
                sockets.append(ws)
                keys.append(key)

        # Keep the first group reading during the last group's connection burst.
        spans = []
        if lane is not None:
            await asyncio.to_thread(_barrier.wait, 60)
        begin = time.perf_counter()
        for seq in range(1, samples + 1):
            start = time.perf_counter()
            complete.clear()
            waiting, confirmed = seq, 0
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
            await await_round()
            end = time.perf_counter()
            costs.append(1000 * (end - start))
            if lane is not None:
                spans.append((start, end))
                await asyncio.to_thread(_barrier.wait, 30)
        seconds = time.perf_counter() - begin
        rates = [n / max(1.0e-6, b - a) for n, a, b in zip(observed, first, last)]
        if tokens:
            # Let character inertia decay before the shutdown. Do not count these checks as timed rounds.
            for seq in range(samples + 1, samples + 9):
                complete.clear()
                waiting, confirmed = seq, 0
                for ws in sockets:
                    await ws.send_json(dict(seq=seq, move=[0, 0]))
                await await_round()
        if signal:
            require(len(witnessed) == count, "Not all clients observed the shared state")
        return dict(
            **({"spans": spans} if lane is not None else {}),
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


def _prepare_driver(barrier):
    global _barrier
    _barrier = barrier


def _run_driver(*args):
    try:
        return asyncio.run(test_room(*args))
    except BaseException:
        _barrier.abort()
        raise


def parallel_load(url, count, rounds, shards, interest, signal, tokens, turn_every):
    """One independent loop per world, with one shared round boundary."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    from threading import BrokenBarrierError

    ctx = multiprocessing.get_context("spawn")
    barrier = ctx.Barrier(shards)
    with ProcessPoolExecutor(
        max_workers=shards, mp_context=ctx, initializer=_prepare_driver, initargs=(barrier,)
    ) as pool:
        jobs = [
            pool.submit(
                _run_driver,
                url,
                len(range(i, count, shards)),
                rounds,
                1,
                interest,
                signal,
                tokens[i::shards] if tokens else None,
                turn_every,
                i,
            )
            for i in range(shards)
        ]
        try:
            parts = [job.result() for job in jobs]
        except BrokenBarrierError as err:
            for job in jobs:
                problem = job.exception()
                if problem and not isinstance(problem, BrokenBarrierError):
                    raise problem from err
            raise ValueError("Load drivers timed out at a round boundary") from err

    # perf_counter shares a monotonic clock across processes. Each round is the
    # interval from the first driver sending to the last driver confirming.
    spans = [
        (min(p["spans"][i][0] for p in parts), max(p["spans"][i][1] for p in parts)) for i in range(rounds)
    ]
    elapsed = spans[-1][1] - spans[0][0]
    durations = sorted(1000 * (end - start) for start, end in spans)

    def total(key):
        return sum(p[key] for p in parts)

    def mean(key):
        return sum(p[key] * p["clients"] for p in parts) / count

    return dict(
        clients=count,
        rounds=rounds,
        interest=interest,
        turn_every=turn_every,
        shards=shards,
        connections_by_shard=[p["clients"] for p in parts],
        confirmations_by_shard=[p["state_witnesses"] for p in parts],
        mean_visible=round(mean("mean_visible"), 2),
        state_witnesses=total("state_witnesses"),
        decoded_snapshots=total("decoded_snapshots"),
        received=total("received"),
        client_hz=round(mean("client_hz"), 3),
        slowest_hz=min(p["slowest_hz"] for p in parts),
        elapsed=elapsed,
        ack_hz=round(rounds / elapsed, 3),
        p95_round_ms=round(durations[math.ceil(rounds * 0.95) - 1], 3),
        mean_snapshot_bytes=round(mean("mean_snapshot_bytes")),
        acknowledgments=total("acknowledgments"),
    )


async def check_reconnect(url, store, tokens, shards, signal, samples, roaming=False):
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
            uid = (
                profile_id(revision, token)
                if roaming
                else hashlib.sha256((revision + str(shard) + token).encode()).hexdigest()[:24]
            )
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
            return dict(
                id=ident,
                results=history,
                resumed=hello["resumed"],
                shard=last.get("zone", hello["shard"]),
                **last,
            )


if __name__ == "__main__":
    job = Path(sys.argv[1])
    try:
        asyncio.run(run(job))
    finally:
        (job / "closed").touch()
