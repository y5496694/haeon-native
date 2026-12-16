"""HTTP game files and a bounded WebSocket input channel to HaeonHost."""

import asyncio
import json
import math
import mimetypes
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import ClientSession, WSMsgType, web
from spec import check, require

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


class Authority:
    def __init__(self, root, limit):
        self.root = root
        self.limit = limit
        self.users = {}
        self.count = 0
        self.proc = None
        self.ready = {}
        self.game = json.loads((root / "game.json").read_text(encoding="utf8"))

    async def start(self):
        host = BIN / ("HaeonHost.exe" if sys.platform == "win32" else "HaeonHost")
        self.proc = await asyncio.create_subprocess_exec(
            str(host),
            str(self.root),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            limit=8 * 1024 * 1024,
        )
        self.ready = json.loads(await asyncio.wait_for(self.proc.stdout.readline(), 45))
        require(self.ready.get("revision") == self.game["revision"], "Host failed to load game")

    async def socket(self, req):
        if not self.limit:
            raise web.HTTPNotFound()
        origin = req.headers.get("Origin")
        if origin and urlsplit(origin).netloc != req.host:
            raise web.HTTPForbidden()
        if len(self.users) >= self.limit:
            raise web.HTTPServiceUnavailable(text="Room full")
        ws = web.WebSocketResponse(max_msg_size=2048, heartbeat=15, compress=False)
        ident = secrets.token_hex(6)
        u = {"input": {"seq": 0}, "last": 0, "ws": ws, "joined": False}
        self.users[ident] = u
        clock = asyncio.get_running_loop().time
        try:
            await ws.prepare(req)
            await ws.send_json({"id": ident, "revision": self.game["revision"], "hz": 20})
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
            self.users.pop(ident, None)
        return ws

    async def loop(self):
        clock = asyncio.get_running_loop().time
        deadline = clock()
        while True:
            now = clock()
            participants = {}
            for k, u in list(self.users.items()):
                if not u["joined"]:
                    continue
                msg = u["input"].copy()
                if now - u["last"] > 0.45:
                    msg = {"seq": msg["seq"]}
                participants[k] = msg
                u["input"].update(use=False, jump=False, buttons=[])
            if participants or self.count:
                self.proc.stdin.write((encode(dict(players=participants, frames=3)) + "\n").encode())
                await self.proc.stdin.drain()
                line = await asyncio.wait_for(self.proc.stdout.readline(), 20)
                require(line and not line.startswith(b'{"error"'), "Simulation stopped")
                payload = line.decode().rstrip()

                async def send(k, payload=payload):
                    if k not in self.users:
                        return
                    ws = self.users[k]["ws"]
                    try:
                        await asyncio.wait_for(ws.send_str(payload), 0.04)
                    except (TimeoutError, ConnectionError, RuntimeError):
                        self.users.pop(k, None)
                        asyncio.create_task(ws.close())

                await asyncio.gather(*(send(k) for k in participants))
            self.count = len(participants)
            deadline = max(deadline + 0.05, clock() - 0.1)
            await asyncio.sleep(max(0, deadline - clock()))


async def run(job):
    cfg = json.loads((job / "config.json").read_text(encoding="utf8"))
    root = Path(cfg["root"])
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf8"))
    allowed = set(manifest["sha256"])
    room = Authority(root, cfg["players"])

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
            dict(players=room.limit, online=len(room.users), revision=room.game["revision"])
        )

    app = web.Application(client_max_size=2048)
    app.router.add_get("/room", room.socket)
    app.router.add_get("/room.json", config)
    app.router.add_get("/{file:.*}", content)
    runner = web.AppRunner(app, access_log=None)
    task = None
    try:
        if room.limit:
            await room.start()
            task = asyncio.create_task(room.loop())
        await runner.setup()
        site = web.TCPSite(runner, cfg["bind"], cfg["port"])
        await site.start()
        host, port = runner.addresses[0][:2]
        tmp = job / "ready.tmp"
        tmp.write_text(
            encode(dict(url=f"http://{host}:{port}/", players=room.limit, session=job.name)),
            encoding="utf8",
        )
        tmp.replace(job / "ready.json")
        while not (job / "stop").exists():
            if task and task.done():
                await task
            await asyncio.sleep(0.1)
    finally:
        if task:
            task.cancel()
        for user in list(room.users.values()):
            await user["ws"].close()
        if room.proc and room.proc.returncode is None:
            room.proc.stdin.close()
            try:
                await asyncio.wait_for(room.proc.wait(), 3)
            except TimeoutError:
                room.proc.terminate()
        await runner.cleanup()


async def test_room(url, count, samples):
    """Measure only our disposable local service. Wait for every input acknowledgment."""
    import statistics
    import time
    from contextlib import AsyncExitStack

    require(2 <= count <= 32 and 10 <= samples <= 1200, "Use 2..32 participants and 10..1200 updates")
    async with ClientSession() as client, AsyncExitStack() as cleanup:
        sockets = []
        keys = []
        for _ in range(count):
            ws = await cleanup.enter_async_context(client.ws_connect(url + "room", max_msg_size=8388608))
            sockets.append(ws)
            keys.append((await ws.receive_json(timeout=10))["id"])

        async def target(ws, player, seq):
            for _ in range(250):
                msg = await ws.receive_str(timeout=10)
                state = json.loads(msg)
                if state["players"][player]["ack"] >= seq:
                    require(len(state["players"]) == count, "Client disconnected")
                    return state["world"]["frame"], len(msg.encode("utf8"))
            raise ValueError("No acknowledgment")

        costs = []
        sizes = []
        begin = time.perf_counter()
        for seq in range(1, samples + 1):
            start = time.perf_counter()
            for i, ws in enumerate(sockets):
                await ws.send_json(dict(seq=seq, move=[0, 0.2], look=[0, (i * 360 / count) % 360]))
            reports = await asyncio.gather(*(target(w, k, seq) for w, k in zip(sockets, keys)))
            sizes.extend(b for _, b in reports)
            costs.append(1000 * (time.perf_counter() - start))
        seconds = time.perf_counter() - begin
        return dict(
            clients=count,
            rounds=samples,
            elapsed=seconds,
            ack_hz=round(samples / seconds, 3),
            p95_round_ms=round(sorted(costs)[math.ceil(samples * 0.95) - 1], 3),
            mean_snapshot_bytes=round(statistics.mean(sizes)),
            acknowledgments=count * samples,
        )


async def join(url, ops):
    check(ops, "ops")
    require(
        all(op["op"] in ("step", "state", "assert") for op in ops),
        "Remote clients accept step/state/assert only",
    )
    async with ClientSession() as client:
        async with client.ws_connect(url.rstrip("/") + "/room", max_msg_size=8388608, timeout=10) as ws:
            hello = await ws.receive_json(timeout=10)
            ident = hello["id"]
            seq = 0
            history = []

            async def receive():
                msg = await ws.receive_json(timeout=10)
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
                    for i in range(0, op.get("frames", 1), 3):
                        seq += 1
                        msg = {
                            k: v
                            for k, v in op.items()
                            if k not in ("op", "frames") and (not i or k not in ("buttons", "jump", "use"))
                        }
                        await ws.send_json(dict(msg, seq=seq))
                        while last["self"]["ack"] < seq:
                            last = await receive()
            return dict(id=ident, results=history, **last)


if __name__ == "__main__":
    job = Path(sys.argv[1])
    try:
        asyncio.run(run(job))
    finally:
        (job / "closed").touch()
