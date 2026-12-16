"""HTTP game files and a bounded WebSocket input channel to HaeonHost."""

import asyncio
import hashlib
import json
import math
import mimetypes
import re
import secrets
import sys
import zlib
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import ClientSession, TCPConnector, WSMsgType, web
from spec import check, require
from storage import Store

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
BIN = Path(__file__).resolve().parents[1] / "bin"


def encode(x):
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def controls(msg, last, keys):
    require(
        type(msg) is dict and msg.keys() <= {"seq", "move", "look", "jump", "use", "buttons", "sprint"},
        "Input only",
    )
    seq = msg.get("seq")
    require(type(seq) is int and last < seq <= 2147483647, "Out-of-order input")
    for field, maximum in (("move", 1), ("look", 360)):
        a = msg.get(field, [0, 0])
        require(
            type(a) is list
            and len(a) == 2
            and all(type(n) in (int, float) and math.isfinite(n) and abs(n) <= maximum for n in a),
            "Invalid axis",
        )
    keys_in = msg.get("buttons", [])
    require(
        type(keys_in) is list
        and len(keys_in) <= 16
        and all(isinstance(k, str) and k in keys for k in keys_in),
        "Invalid binding",
    )
    for key in ("jump", "use", "sprint"):
        require(type(msg.get(key, False)) is bool, "Invalid switch")
    return msg


def difference(before, after):
    """Only patch a world with consecutive ordered WebSocket delivery."""
    changes = {k: v for k, v in after.items() if k != "bodies" and before.get(k) != v}
    bodies = {
        k: {f: value for f, value in body.items() if before["bodies"].get(k, {}).get(f) != value}
        for k, body in after["bodies"].items()
        if before["bodies"].get(k) != body
    }
    return dict(
        base=before["frame"],
        world=changes,
        changed=bodies,
        drop=sorted(before["bodies"].keys() - after["bodies"].keys()),
    )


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
        self.previous = None
        self.sent = 0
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

    async def socket(self, req):
        if not self.limit:
            raise web.HTTPNotFound()
        origin = req.headers.get("Origin")
        if origin and urlsplit(origin).netloc != req.host:
            raise web.HTTPForbidden()
        if len(self.users) >= self.limit:
            raise web.HTTPServiceUnavailable(text="Room full")
        protocols = [p.strip() for p in req.headers.get("Sec-WebSocket-Protocol", "").split(",")]
        tokens = [p[8:] for p in protocols if re.fullmatch(r"session\.[0-9a-f]{64}", p)]
        token = tokens[0] if tokens else secrets.token_hex(32)
        ident = hashlib.sha256((self.game["revision"] + str(self.index) + token).encode()).hexdigest()[:24]
        if ident in self.users:
            raise web.HTTPConflict(text="Profile already present")
        packed = "haeon.pack.v1" in protocols
        delta = packed or "haeon.delta.v1" in protocols
        ws = web.WebSocketResponse(
            max_msg_size=2048,
            heartbeat=15,
            compress=False,
            protocols=["haeon.pack.v1"]
            if packed
            else ["haeon.delta.v1"]
            if delta
            else ["haeon"]
            if "haeon" in protocols
            else [],
        )
        saved = None
        if self.store and tokens:
            saved = self.dirty.get(ident) or self.saving.get(ident) or self.store.peer(self.index, ident)
        u = {"input": {"seq": 0}, "last": 0, "ws": ws, "joined": False}
        u["packed"] = packed
        u["delta"] = delta
        u["sync"] = False
        u["restore"] = saved
        u["persistent"] = bool(tokens)
        self.users[ident] = u
        clock = asyncio.get_running_loop().time
        try:
            await ws.prepare(req)
            await ws.send_json(
                {
                    "id": ident,
                    "shard": self.index,
                    "revision": self.game["revision"],
                    "hz": self.hz,
                    "resumed": bool(saved),
                }
            )
            u["joined"] = True
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    break
                try:
                    now = clock()
                    require(now - u["last"] > 0.001 or u.get("burst", 0) < 8, "Input rate")
                    u["burst"] = u.get("burst", 0) + 1 if now - u["last"] < 0.01 else 0
                    old = u["input"]
                    event = controls(json.loads(msg.data), old["seq"], self.game.get("bindings", {}))
                    for k in ("use", "jump"):
                        event[k] = event.get(k, False) or old.get(k, False)
                    event["buttons"] = sorted(set(event.get("buttons", []) + old.get("buttons", [])))
                    u.update(input=event, last=now)
                except (ValueError, TypeError, OverflowError, RecursionError):
                    await ws.close(code=1008, message=b"Invalid input")
                    break
        finally:
            if self.users.get(ident) is u:
                self.users.pop(ident, None)
        return ws

    async def loop(self):
        clock = asyncio.get_running_loop().time
        deadline = clock()
        while not self.stopping:
            restores = {}
            tracked = set()
            now = clock()
            participants = {}
            for k, u in list(self.users.items()):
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
                            )
                        )
                        + "\n"
                    ).encode()
                )
                await self.proc.stdin.drain()
                line = await asyncio.wait_for(self.proc.stdout.readline(), 20)
                require(line and not line.startswith(b'{"error"'), "Simulation stopped")
                data = json.loads(line)
                checkpoint = data.pop("checkpoint", None)
                if checkpoint:
                    self.latest = checkpoint["world"]
                    self.dirty.update({k: s for k, s in checkpoint["peers"].items() if k in tracked})
                patch = None
                if (
                    self.previous is not None
                    and self.sent % 40
                    and any(u["delta"] and u["sync"] for u in self.users.values())
                ):
                    patch = {**data, **difference(self.previous, data["world"])}
                self.previous = data["world"]
                self.sent += 1
                peers = data["players"]
                views = {}

                async def send(k):
                    if k not in self.users:
                        return
                    user = self.users[k]
                    ws = user["ws"]
                    try:
                        use_patch = bool(patch and user["delta"] and user["sync"])
                        center = peers[k]["at"]
                        ids = tuple(
                            uid
                            for uid, p in peers.items()
                            if not self.interest or math.dist(center, p["at"]) <= self.interest
                        )
                        key = (ids, use_patch, user["packed"])
                        if key not in views:
                            packet = patch if use_patch else data
                            views[key] = encode({**packet, "players": {uid: peers[uid] for uid in ids}})

                            if user["packed"]:
                                views[key] = zlib.compress(views[key].encode("utf8"), 1)
                        async with asyncio.timeout(2.0):
                            if user["packed"]:
                                await ws.send_bytes(views[key])
                            else:
                                await ws.send_str(views[key])
                        user["sync"] = True
                    except (TimeoutError, ConnectionError, RuntimeError):
                        self.users.pop(k, None)
                        asyncio.create_task(ws.close())

                await asyncio.gather(*(send(k) for k in participants))
            self.count = len(participants)
            deadline = max(deadline + 1 / self.hz, clock() - 0.1)
            await asyncio.sleep(max(0, deadline - clock()))


async def run(job):
    cfg = json.loads((job / "config.json").read_text(encoding="utf8"))
    root = Path(cfg["root"])
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf8"))
    allowed = set(manifest["sha256"])
    store = Store(cfg["store"], manifest["revision"], cfg["shards"]) if cfg["store"] else None
    rooms = [
        Authority(root, cfg["players"], i, store, cfg["interest"], cfg["hz"]) for i in range(cfg["shards"])
    ]
    room = rooms[0]

    async def socket(req):
        shard = req.query.get("shard")
        if shard is None:
            selected = min(rooms, key=lambda r: len(r.users))
        elif re.fullmatch("[0-9]{1,3}", shard) and int(shard) < len(rooms):
            selected = rooms[int(shard)]
        else:
            raise web.HTTPBadRequest(text="Unknown shard")
        return await selected.socket(req)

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

    async def content(req):
        name = req.match_info.get("file") or "index.html"
        file = (root / name).resolve()
        if name not in allowed or not file.is_relative_to(root):
            raise web.HTTPNotFound()
        return web.FileResponse(
            file,
            headers={
                "Cache-Control": "no-cache",
                "X-Content-Type-Options": "nosniff",
                **({"Content-Type": "application/wasm"} if name.endswith(".wasm") else {}),
            },
        )

    async def config(req):
        return web.json_response(
            dict(
                players=room.limit,
                hz=room.hz,
                online=sum(len(r.users) for r in rooms),
                revision=room.game["revision"],
                shards=[len(r.users) for r in rooms],
                persistent=bool(store),
                capacity=room.limit * len(rooms),
            )
        )

    app = web.Application(client_max_size=2048)
    app.router.add_get("/room", socket)
    app.router.add_get("/room.json", config)
    app.router.add_get("/{file:.*}", content)
    runner = web.AppRunner(app, access_log=None)
    tasks = []
    try:
        if room.limit:
            await asyncio.gather(*(r.start(job) for r in rooms))
            tasks = [asyncio.create_task(r.loop()) for r in rooms]
        await runner.setup()
        site = web.TCPSite(runner, cfg["bind"], cfg["port"])
        await site.start()
        host, port = runner.addresses[0][:2]
        tmp = job / "ready.tmp"
        tmp.write_text(
            encode(
                dict(
                    url=f"http://{host}:{port}/",
                    players=room.limit,
                    hz=room.hz,
                    session=job.name,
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
            for task in tasks:
                if task.done():
                    await task
            await asyncio.sleep(0.1)
            tick += 1
            if tick % 10 == 0:
                await flush()
    finally:
        for r in rooms:
            r.stopping = True
        await asyncio.gather(*tasks, return_exceptions=True)
        try:
            await flush()
        finally:
            if store:
                store.close()
            await asyncio.gather(
                *(u["ws"].close() for r in rooms for u in list(r.users.values())), return_exceptions=True
            )
            for r in rooms:
                if r.proc and r.proc.returncode is None:
                    r.proc.stdin.close()
                    try:
                        await asyncio.wait_for(r.proc.wait(), 3)
                    except TimeoutError:
                        r.proc.terminate()
            await runner.cleanup()


async def test_room(url, count, samples, shards=1):
    """Measure only our disposable local service. Wait for every input acknowledgment."""
    import statistics
    import time
    from contextlib import AsyncExitStack

    require(
        2 <= count <= 512 and shards <= count <= 32 * shards and 10 <= samples <= 1200,
        "Use 2..512 participants, up to 32 per shard and 10..1200 updates",
    )
    async with ClientSession(connector=TCPConnector(limit=0)) as client, AsyncExitStack() as cleanup:
        sockets = []
        keys = []

        async def connect(j):
            ws = await cleanup.enter_async_context(
                client.ws_connect(
                    url + "room?shard=" + str(j % shards), protocols=["haeon.pack.v1"], max_msg_size=8388608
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

        @lru_cache(maxsize=128)
        def decoded(raw):
            obj = json.loads(zlib.decompress(raw))
            return obj["players"], obj["world"].get("frame", obj.get("base")), len(raw), obj.get("base")

        heads = {}

        async def target(ws, player, seq, expected):
            for _ in range(250):
                msg = await ws.receive_bytes(timeout=10)
                players, frame, size, base = decoded(msg)
                require(base is None or heads.get(player) == base, "Missing delta")
                heads[player] = frame
                if players[player]["ack"] >= seq:
                    require(len(players) == expected, "Client disconnected")
                    return frame, size
            raise ValueError("No acknowledgment")

        costs = []
        sizes = []
        begin = time.perf_counter()
        for seq in range(1, samples + 1):
            start = time.perf_counter()
            for i, ws in enumerate(sockets):
                await ws.send_json(dict(seq=seq, move=[0, 0.2], look=[0, (i * 360 / count) % 360]))
            reports = await asyncio.gather(
                *(
                    target(w, k, seq, count // shards + int(j % shards < count % shards))
                    for j, (w, k) in enumerate(zip(sockets, keys))
                )
            )
            sizes.extend(b for _, b in reports)
            costs.append(1000 * (time.perf_counter() - start))
        seconds = time.perf_counter() - begin
        return dict(
            clients=count,
            shards=shards,
            decoded_snapshots=decoded.cache_info().misses,
            rounds=samples,
            elapsed=seconds,
            ack_hz=round(samples / seconds, 3),
            p95_round_ms=round(sorted(costs)[math.ceil(samples * 0.95) - 1], 3),
            mean_snapshot_bytes=round(statistics.mean(sizes)),
            acknowledgments=count * samples,
        )


async def join(url, ops, profile=None, shard=0):
    protocols = ["haeon.pack.v1"]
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
                decoder = zlib.decompressobj()
                plain = decoder.decompress(raw, 8388608)
                require(decoder.eof, "Invalid or oversized shard packet")
                msg = expand(previous, json.loads(plain))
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
