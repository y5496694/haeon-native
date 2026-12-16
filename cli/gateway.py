"""HTTP and WebSocket delivery, usable locally or on independent I/O processes."""

import asyncio
import json
import math
import multiprocessing as mp
import re
import secrets
import socket
import struct
import zlib
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import replication
from aiohttp import WSMsgType, web
from spec import require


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


def merge(old, event):
    for k in ("use", "jump"):
        if old.get(k):
            event[k] = True
    if old.get("buttons"):
        event["buttons"] = sorted(set(event.get("buttons", []) + old["buttons"]))
    return event


class Publisher:
    """Track delta bases independently for the connections served here."""

    def __init__(self, stride=1):
        self.stride = stride
        self.idle_skipped = 0
        self.members = None
        self.users = {}
        self.previous = None
        self.sent = 0
        self.coalesced = 0
        self.packets = 0
        self.volume = 0

    def publish(self, data, roster):
        world = data["world"]
        keyframe = self.sent % 40 == 0
        urgent = keyframe or self.previous is None
        if self.stride > 1:
            members = frozenset(roster.ids)
            urgent = (
                urgent
                or members != self.members
                or any(
                    self.previous.get(key) != world.get(key)
                    for key in ("state", "won", "hidden", "objective", "travel", "cells")
                )
            )
            self.members = members
        self.sent += 1
        self.previous = world
        views = {}
        patches = {}
        for k, user in list(self.users.items()):
            if not user["joined"] or k not in roster.visible:
                continue
            queue = user["outbox"]
            if self.stride > 1:
                block = roster.blocks[roster.index[k]]
                ack = struct.unpack_from("<I", block, 12)[0]
                prompt = roster.labels[struct.unpack_from("<H", block, len(block) - 2)[0]]
                if (
                    not urgent
                    and user["sync"]
                    and user.get("ack") == ack
                    and user.get("prompt") == prompt
                    and self.sent - user["last_send"] < self.stride
                ):
                    self.idle_skipped += 1
                    continue
                user.update(ack=ack, prompt=prompt, last_send=self.sent)
            # Connections may skip different frames. Diff against the last
            # snapshot enqueued for this connection, retaining one shared
            # reference per base instead of copying the world per recipient.
            previous = user.get("basis")
            use_patch = not keyframe and user["delta"] and user["sync"] and previous is not None
            if queue.full():
                # Never stall simulation for a slow reader. A skipped delta invalidates the chain.
                while not queue.empty():
                    queue.get_nowait()
                use_patch = False
                self.coalesced += 1
            ids = roster.visible[k]
            basis = previous["frame"] if use_patch else None
            if use_patch and basis not in patches:
                patches[basis] = {**data, **difference(previous, world)}
            packet = patches[basis] if use_patch else data
            if user["grid"]:
                payload = roster.encode(packet, ids, use_patch)
            else:
                key = (ids, basis, user["packed"])
                if key not in views:
                    text = encode({**packet, "players": roster.players(ids)})
                    views[key] = zlib.compress(text.encode("utf8"), 1) if user["packed"] else text
                payload = views[key]
            queue.put_nowait(payload)
            user["sync"] = True
            user["basis"] = world if user["delta"] else None

    def stats(self):
        return dict(
            clients=len(self.users),
            coalesced=self.coalesced,
            packets=self.packets,
            bytes=self.volume,
            idle_skipped=self.idle_skipped,
        )

    async def write_socket(self, user):
        ws = user["ws"]
        send = ws.send_bytes if user["packed"] else ws.send_str
        try:
            while not ws.closed:
                packet = await user["outbox"].get()
                async with asyncio.timeout(2):
                    await send(packet)
                self.packets += 1
                self.volume += len(packet)
        except (TimeoutError, ConnectionError, RuntimeError):
            await ws.close()


class Front:
    def __init__(self, cfg, hub):
        self.root = Path(cfg["root"])
        self.limit = cfg["players"]
        self.hub = hub
        self.shards = cfg["shards"]
        stride = cfg.get("hz", 20) // cfg["idle_hz"] if cfg.get("idle_hz") else 1
        self.views = [Publisher(stride) for _ in range(self.shards)]
        self.allowed = set(json.loads((self.root / "manifest.json").read_text(encoding="utf8"))["sha256"])
        self.bindings = json.loads((self.root / "game.json").read_text(encoding="utf8")).get("bindings", {})

    def shard(self, req, default=None):
        key = req.query.get("shard", default)
        if key is None:
            return None
        if not re.fullmatch("[0-9]{1,3}", key) or int(key) >= self.shards:
            raise web.HTTPBadRequest(text="Unknown shard")
        return int(key)

    async def socket(self, req):
        shard = self.shard(req)
        if not self.limit:
            raise web.HTTPNotFound()
        origin = req.headers.get("Origin")
        if origin and urlsplit(origin).netloc != req.host:
            raise web.HTTPForbidden()
        protocols = [p.strip() for p in req.headers.get("Sec-WebSocket-Protocol", "").split(",")]
        tokens = [p[8:] for p in protocols if re.fullmatch(r"session\.[0-9a-f]{64}", p)]
        token = tokens[0] if tokens else secrets.token_hex(32)
        grid = replication.PROTOCOL in protocols
        packed = grid or "haeon.pack.v1" in protocols
        delta = packed or "haeon.delta.v1" in protocols
        ws = web.WebSocketResponse(
            max_msg_size=2048,
            heartbeat=15,
            compress=False,
            protocols=[replication.PROTOCOL]
            if grid
            else ["haeon.pack.v1"]
            if packed
            else ["haeon.delta.v1"]
            if delta
            else ["haeon"]
            if "haeon" in protocols
            else [],
        )
        task = asyncio.create_task(self.hub.reserve(shard, token, bool(tokens)))
        try:
            hello = await asyncio.shield(task)
        except asyncio.CancelledError:

            def release(done):
                if not done.cancelled() and not done.exception():
                    info = done.result()
                    self.hub.leave(info["shard"], info["id"])

            task.add_done_callback(release)
            raise
        shard, ident = hello["shard"], hello["id"]
        view = self.views[shard]
        u = dict(
            ws=ws,
            grid=grid,
            packed=packed,
            delta=delta,
            sync=False,
            joined=False,
            shard=shard,
            outbox=asyncio.Queue(maxsize=3),
        )
        writer = None
        view.users[ident] = u
        clock = asyncio.get_running_loop().time
        last, seq, burst = 0, 0, 0
        try:
            await ws.prepare(req)
            await ws.send_json(hello)
            writer = asyncio.create_task(view.write_socket(u))
            u["joined"] = True
            self.hub.join(shard, ident)
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    break
                try:
                    now = clock()
                    require(now - last > 0.001 or burst < 8, "Input rate")
                    burst = burst + 1 if now - last < 0.01 else 0
                    event = controls(json.loads(msg.data), seq, self.bindings)
                    last, seq = now, event["seq"]
                    self.hub.input(u["shard"], ident, event)
                except (ValueError, TypeError, OverflowError, RecursionError):
                    await ws.close(code=1008, message=b"Invalid input")
                    break
        finally:
            shard = u["shard"]
            view = self.views[shard]
            if view.users.get(ident) is u:
                view.users.pop(ident)
                self.hub.leave(shard, ident)
            if writer:
                writer.cancel()
                await asyncio.gather(writer, return_exceptions=True)
        return ws

    def transfer(self, uid, source, target):
        u = self.views[source].users.pop(uid, None)
        if u:
            u["shard"] = target
            u["sync"] = False
            u.pop("basis", None)
            # The first destination snapshot is always complete. A delta in
            # the old world cannot serve as its base even at the same frame.
            while not u["outbox"].empty():
                u["outbox"].get_nowait()
            self.views[target].users[uid] = u

    def disconnect(self, shard, uid):
        user = self.views[shard].users.get(uid)
        if user and not user["ws"].closed:
            asyncio.create_task(user["ws"].close(code=1008, message=b"Pending input limit"))

    def forward(self, index, doc, raw, count, filtered):
        view = self.views[index]
        if view.users:
            view.publish(doc, replication.Roster(doc, raw, count, False, filtered, view.users))
        else:
            view.previous = None
        return view.stats()

    async def native(self, req):
        shard = self.shard(req, "0")
        # One outstanding request per session. Respond only after its input was simulated.
        if not self.limit:
            raise web.HTTPNotFound()
        if req.headers.get("Origin") or req.content_type != "application/json":
            raise web.HTTPForbidden()
        token = req.headers.get("X-Haeon-Profile", "")
        if not re.fullmatch("[a-f0-9]{64}", token):
            raise web.HTTPForbidden()
        try:
            doc = await req.json()
            require(isinstance(doc, dict), "Bad input")
            if not isinstance(doc.get("revision"), str):
                raise ValueError("Revision required")
            controls(doc.get("input"), 0, self.bindings)
        except (ValueError, TypeError, RecursionError, OverflowError):
            raise web.HTTPBadRequest(text="Invalid controls")
        payload = await self.hub.native(shard, token, req.headers.get("X-Haeon-Temporary") != "1", doc)
        return web.Response(
            body=payload, content_type="application/json", headers={"Cache-Control": "no-store"}
        )

    async def config(self, req):
        return web.json_response(await self.hub.config())

    async def content(self, req):
        name = req.match_info.get("file") or "index.html"
        file = (self.root / name).resolve()
        if name not in self.allowed or not file.is_relative_to(self.root):
            raise web.HTTPNotFound()
        return web.FileResponse(
            file,
            headers={
                "Cache-Control": "no-cache",
                "X-Content-Type-Options": "nosniff",
                **({"Content-Type": "application/wasm"} if name.endswith(".wasm") else {}),
            },
        )

    async def runner(self):
        app = web.Application(client_max_size=2048)
        app.router.add_post("/input", self.native)
        app.router.add_get("/room", self.socket)
        app.router.add_get("/room.json", self.config)
        app.router.add_get("/{file:.*}", self.content)
        runner = web.AppRunner(app, access_log=None, shutdown_timeout=2)
        await runner.setup()
        return runner

    async def shutdown(self):
        await asyncio.gather(
            *(u["ws"].close() for v in self.views for u in list(v.users.values())), return_exceptions=True
        )


# Only inherited socket pairs carry these messages. The child receives public
# world data and visibility indices. Spawn points and checkpoints stay private.
PREFIX = struct.Struct("!II")


class Channel:
    def __init__(self, reader, writer):
        self.reader = reader
        self.writer = writer

    def send(self, doc, payload=b""):
        raw = encode(doc).encode()
        self.writer.write(PREFIX.pack(len(raw), len(payload)) + raw + payload)

    async def receive(self):
        length, size = PREFIX.unpack(await self.reader.readexactly(PREFIX.size))
        require(length <= 16 * 1024 * 1024 and size <= 16 * 1024 * 1024, "Oversized internal packet")
        return json.loads(await self.reader.readexactly(length)), await self.reader.readexactly(size)

    def close(self):
        self.writer.close()


ERRORS = {
    e.status_code: e
    for e in (web.HTTPBadRequest, web.HTTPConflict, web.HTTPNotFound, web.HTTPServiceUnavailable)
}


class Remote:
    """Collect a batch of input events per loop turn, preserving action edges."""

    def __init__(self, channel):
        self.channel = channel
        self.next = 0
        self.futures = {}
        self.events = {}
        self.scheduled = False
        self.closed = False

    async def call(self, op, *args):
        if self.closed:
            raise web.HTTPServiceUnavailable()
        self.next += 1
        key = self.next
        f = self.futures[key] = asyncio.get_running_loop().create_future()
        try:
            self.channel.send(dict(op=op, key=key, args=args))
            return await asyncio.wait_for(f, 10)
        except TimeoutError:
            self.abort()
            raise web.HTTPServiceUnavailable()
        finally:
            self.futures.pop(key, None)

    def abort(self):
        self.closed = True
        self.channel.close()
        for f in self.futures.values():
            if not f.done():
                f.set_exception(web.HTTPServiceUnavailable())

    def reserve(self, *args):
        return self.call("reserve", *args)

    def config(self):
        return self.call("config")

    def native(self, *args):
        return self.call("native", *args)

    def join(self, shard, uid):
        self.channel.send(dict(op="join", shard=shard, uid=uid))

    def leave(self, shard, uid):
        self.events.pop((shard, uid), None)
        if not self.closed:
            self.channel.send(dict(op="leave", shard=shard, uid=uid))

    def input(self, shard, uid, event):
        key = (shard, uid)
        self.events[key] = merge(self.events.get(key, {}), event)
        if not self.scheduled:
            self.scheduled = True
            asyncio.get_running_loop().call_soon(self.flush)

    def flush(self):
        self.scheduled = False
        if self.events and not self.closed:
            self.channel.send(dict(op="input", events=[[k, u, v] for (k, u), v in self.events.items()]))
            self.events.clear()

    async def read(self, front):
        self.channel.send(dict(op="ready"))
        while True:
            packet, raw = await self.channel.receive()
            if "key" in packet:
                f = self.futures.get(packet["key"])
                if f is not None and not f.done():
                    if "error" in packet:
                        f.set_exception(ERRORS[packet["error"]](text=packet["text"]))
                    else:
                        f.set_result(packet.get("value", raw))
                continue
            if packet.get("op") == "disconnect":
                front.disconnect(packet["shard"], packet["uid"])
                continue
            if packet.get("op") == "transfer":
                self.flush()
                front.transfer(packet["uid"], packet["source"], packet["target"])
                continue
            if packet.get("op") == "stop":
                break
            index = packet["shard"]
            stats = front.forward(index, packet["world"], raw, packet["count"], packet["filtered"])
            self.channel.send(dict(op="published", shard=index, stats=stats))
            await self.channel.writer.drain()


async def serve_worker(cfg, listener, pipe):
    listener.settimeout(0.4)
    remote = Remote(Channel(*await asyncio.open_connection(sock=pipe)))
    front = Front(cfg, remote)
    runner = await front.runner()
    loop = asyncio.get_running_loop()

    # Accept blocking connections on the shared listener. Give each accepted
    # socket to exactly one event loop, including Windows completion ports.
    async def accept():
        while True:
            try:
                conn, _ = await asyncio.to_thread(listener.accept)
            except (TimeoutError, BlockingIOError, ConnectionAbortedError):
                continue
            conn.setblocking(False)
            try:
                await loop.connect_accepted_socket(runner.server, conn)
            except OSError:
                conn.close()

    deliveries = asyncio.create_task(remote.read(front))
    accepting = asyncio.create_task(accept())
    try:
        done, _ = await asyncio.wait([deliveries, accepting], return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            await task
    finally:
        accepting.cancel()
        deliveries.cancel()
        remote.abort()
        listener.close()
        await asyncio.gather(accepting, deliveries, return_exceptions=True)
        await front.shutdown()
        await runner.cleanup()


def worker(cfg, listener, pipe):
    try:
        asyncio.run(serve_worker(cfg, listener, pipe))
    except (asyncio.IncompleteReadError, ConnectionError):
        pass


class Bridge:
    def __init__(self, channel, proc, hub):
        self.channel = channel
        self.process = proc
        self.hub = hub
        self.ready = asyncio.Event()
        self.pending = defaultdict(int)
        self.stats = {}
        self.calls = set()
        self.task = asyncio.create_task(self.run())

    async def reply(self, p):
        try:
            method = {"reserve": self.hub.reserve, "config": self.hub.config, "native": self.hub.native}[
                p["op"]
            ]
            result = await method(*p["args"])
            if isinstance(result, bytes):
                self.channel.send(dict(key=p["key"]), result)
            else:
                self.channel.send(dict(key=p["key"], value=result))
        except web.HTTPException as exc:
            self.channel.send(dict(key=p["key"], error=exc.status, text=exc.text))

    async def run(self):
        try:
            while True:
                p, _ = await self.channel.receive()
                op = p["op"]
                if op == "ready":
                    self.ready.set()
                elif op == "input":
                    for event in p["events"]:
                        self.hub.input(*event)
                elif op == "join":
                    self.hub.join(p["shard"], p["uid"])
                elif op == "leave":
                    self.hub.leave(p["shard"], p["uid"])
                elif op == "published":
                    self.pending[p["shard"]] -= 1
                    self.stats[p["shard"]] = p["stats"]
                elif op == "native":
                    call = asyncio.create_task(self.reply(p))
                    self.calls.add(call)
                    call.add_done_callback(self.calls.discard)
                else:
                    await self.reply(p)
        finally:
            self.ready.set()
            for call in self.calls:
                call.cancel()
            await asyncio.gather(*self.calls, return_exceptions=True)

    def publish(self, index, doc, raw):
        if self.pending[index] >= 3:
            # The next difference is calculated in the worker against the last delivered frame.
            return False
        self.channel.send(doc, raw)
        self.pending[index] += 1
        return True

    async def close(self):
        if not self.task.done():
            try:
                self.channel.send(dict(op="stop"))
            except OSError:
                pass
        await asyncio.to_thread(self.process.join, 3)
        if self.process.is_alive():
            self.process.terminate()
            await asyncio.to_thread(self.process.join, 2)
        self.channel.close()
        self.task.cancel()
        await asyncio.gather(self.task, return_exceptions=True)
        self.process.close()


class Gateways:
    def __init__(self, cfg, hub):
        self.cfg = cfg
        self.hub = hub
        self.workers = []
        self.local = None
        self.runner = None

    async def start(self):
        cfg = self.cfg
        if not cfg.get("workers"):
            self.local = Front(cfg, self.hub)
            self.runner = await self.local.runner()
            await web.TCPSite(self.runner, cfg["bind"], cfg["port"]).start()
            return self.runner.addresses[0][:2]
        context = mp.get_context("spawn")
        with socket.socket() as listener:
            listener.bind((cfg["bind"], cfg["port"]))
            listener.listen(1024)
            listener.settimeout(0.4)
            for _ in range(cfg["workers"]):
                parent, child = socket.socketpair()
                try:
                    proc = context.Process(target=worker, args=(cfg, listener, child), daemon=True)
                    proc.start()
                finally:
                    child.close()
                self.workers.append(
                    Bridge(Channel(*await asyncio.open_connection(sock=parent)), proc, self.hub)
                )
            await asyncio.wait_for(asyncio.gather(*(w.ready.wait() for w in self.workers)), 30)
            self.check()
            return listener.getsockname()

    def check(self):
        for w in self.workers:
            if w.task.done():
                w.task.result()
                raise RuntimeError("Lost delivery worker")

    def transfer(self, uid, source, target):
        if self.local:
            self.local.transfer(uid, source, target)
        for worker in self.workers:
            worker.channel.send(dict(op="transfer", uid=uid, source=source, target=target))

    def stats(self, index):
        if self.local:
            return [self.local.views[index].stats()]
        return [w.stats.get(index, {}) for w in self.workers]

    def publish(self, index, data, roster, raw, count, persist, filtered):
        if self.local:
            self.local.views[index].publish(data, roster)
            return 0
        end = count * replication.PLAYER.size
        if persist:
            raw = raw[:end] + raw[end + 12 * count :]
        packet = dict(
            shard=index,
            count=count,
            filtered=filtered,
            world={**data, "labels": roster.labels, "regions": {}},
        )
        return sum(not w.publish(index, packet, raw) for w in self.workers)

    async def close(self):
        if self.runner:
            await self.local.shutdown()
            await self.runner.cleanup()
        await asyncio.gather(*(w.close() for w in self.workers))
