"""Private coordinator-to-simulator transport. No client profile keys cross this link."""

import asyncio
import ipaddress
import json
import re
import secrets
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientSession, WSMsgType, web
from hosting import Simulation
from spec import VERSION, require

LIMIT = 16 * 1024 * 1024


def key_at(path, create=False):
    if create and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(mode=0o600, exist_ok=False)
        path.write_text(secrets.token_hex(32), encoding="ascii")
    key = path.read_text(encoding="ascii").strip()
    require(re.fullmatch("[a-f0-9]{64}", key), "Expected a 32-byte hexadecimal node key")
    return key


def inventory(file, webroot):
    p = Path(file).resolve()
    require(not p.is_relative_to(webroot), "Node manifest belongs outside the web export")
    rows = json.loads(p.read_text(encoding="utf8"))
    require(isinstance(rows, list) and 1 <= len(rows) <= 128, "Use an array of 1..128 simulation nodes")
    nodes = []
    for row in rows:
        require(type(row) is dict and set(row) == {"url", "key"}, "Expected url and key file per node")
        url = row["url"].rstrip("/")
        u = urlsplit(url)
        require(
            u.scheme in ("http", "https")
            and u.hostname
            and not u.username
            and not u.password
            and not u.fragment
            and not u.query
            and u.port != 0,
            "Invalid node origin",
        )
        if u.scheme == "http":
            require(
                u.hostname == "localhost" or ipaddress.ip_address(u.hostname).is_private,
                "Use HTTPS outside a private network",
            )
        key = (p.parent / row["key"]).resolve()
        require(not key.is_relative_to(webroot), "Node key belongs outside the web export")
        key_at(key)
        require(all(n["url"] != url for n in nodes), "Duplicate node URL")
        nodes.append(dict(url=url, key=str(key)))
    return nodes


class RemoteSimulation(Simulation):
    """Reuse the supervisor's rollback point, input batch, slot accounting and replay checks."""

    def __init__(self, *args, nodes):
        super().__init__(*args)
        self.nodes = nodes
        self.current = None
        self.next = self.index % len(nodes)
        self.client = self.ws = None
        self.changes = 0
        self.down = 0
        self.reader = None

    async def pump(self):
        # Read control frames even while a dormant world has no active users.
        try:
            async for msg in self.ws:
                await self.inbox.put(msg)
        except (ClientError, ConnectionError, OSError):
            pass
        finally:
            if not self.inbox.full():
                self.inbox.put_nowait(None)

    def alive(self):
        return (
            self.ws is not None
            and not self.ws.closed
            and self.reader is not None
            and not self.reader.done()
        )

    async def spawn(self):
        for _ in self.nodes:
            index = self.next
            self.next = (index + 1) % len(self.nodes)
            node = self.nodes[index]
            self.client = ClientSession()
            try:
                async with asyncio.timeout(6):
                    key = key_at(Path(node["key"]))
                    self.ws = await self.client.ws_connect(
                        node["url"] + "/simulation",
                        headers={"Authorization": "Bearer " + key},
                        max_msg_size=LIMIT,
                        heartbeat=15,
                    )
                    await self.ws.send_json(
                        dict(version=VERSION, revision=self.revision, shard=self.index, save=self.save)
                    )
                    msg = await self.ws.receive()
                    if msg.type != WSMsgType.TEXT or json.loads(msg.data).get("ready") != self.revision:
                        raise ConnectionError("Node did not accept revision")
                    if self.current is not None and self.current != index:
                        self.changes += 1
                    self.current = index
                    self.inbox = asyncio.Queue(maxsize=3)
                    self.reader = asyncio.create_task(self.pump())
                    self.running = True
                    return
            except (ClientError, TimeoutError, ConnectionError, OSError):
                self.down += 1
                await self.close(force=True)
        raise ConnectionError(
            "No available simulation node with compatible version, key, revision and capacity"
        )

    async def close(self, force=False):
        self.running = False
        if self.reader is not None:
            self.reader.cancel()
            await asyncio.gather(self.reader, return_exceptions=True)
            self.reader = None
        if self.client:
            if self.ws and not self.ws.closed:
                try:
                    await asyncio.wait_for(self.ws.close(), 1)
                except (ClientError, TimeoutError, ConnectionError, OSError):
                    pass
            await self.client.close()
        self.ws = self.client = None

    async def exchange(self, command):
        try:
            await self.ws.send_json(command)
            first = await self.inbox.get()
            if first is None or first.type != WSMsgType.TEXT:
                raise EOFError("Node disconnected")
            doc = json.loads(first.data)
            require("error" not in doc, "Remote host rejected the batch")
            second = await self.inbox.get()
            if second is None or second.type != WSMsgType.BINARY:
                raise EOFError("Truncated remote snapshot")
            return doc, second.data
        except ClientError as exc:
            raise ConnectionError("Simulation transport lost") from exc

    def metrics(self):
        return dict(
            **super().metrics(), node=self.current, node_changes=self.changes, unavailable=self.down
        )


async def serve(job, cfg):
    root = Path(cfg["root"])
    revision = json.loads((root / "game.json").read_text(encoding="utf8"))["revision"]
    key = key_at(Path(cfg["key"]))
    sessions = {}
    closing = False
    served = 0

    async def handle(req):
        nonlocal served
        if req.headers.get("Origin") or not secrets.compare_digest(
            req.headers.get("Authorization", "").encode(), ("Bearer " + key).encode()
        ):
            raise web.HTTPForbidden()
        if closing or len(sessions) >= cfg["slots"]:
            raise web.HTTPServiceUnavailable()
        ws = web.WebSocketResponse(max_msg_size=LIMIT, heartbeat=15, compress=False)
        sessions[ws] = dict(shard=None, batches=0)
        host = None
        try:
            await ws.prepare(req)
            async with asyncio.timeout(8):
                request = await ws.receive_json()
            if request.get("revision") != revision or request.get("version") != VERSION:
                await ws.close(code=1008, message=b"Incompatible game")
                return ws
            shard = request["shard"]
            require(type(shard) is int and 0 <= shard < 128, "Invalid shard")
            sessions[ws]["shard"] = shard
            host = Simulation(root, shard, revision, 0)
            with tempfile.TemporaryDirectory(dir=job) as work:
                saved = request.get("save")
                try:
                    await host.start(Path(work), json.dumps(saved) if saved else None)
                    await ws.send_json({"ready": revision})
                    async for msg in ws:
                        if msg.type != WSMsgType.TEXT:
                            break
                        try:
                            data, raw = await asyncio.wait_for(host.exchange(json.loads(msg.data)), 10)
                        except ValueError:
                            await ws.send_json(dict(error="Invalid simulation input"))
                            break
                        sessions[ws]["batches"] += 1
                        served += 1
                        await ws.send_json(data)
                        await ws.send_bytes(raw)
                finally:
                    await host.close(force=True)
        except (EOFError, ConnectionError, ClientError, TimeoutError, OSError):
            pass
        finally:
            sessions.pop(ws, None)
            await ws.close()
        return ws

    app = web.Application(client_max_size=LIMIT)
    app.router.add_get("/simulation", handle)
    runner = web.AppRunner(app, access_log=None, shutdown_timeout=3)
    await runner.setup()
    try:
        await web.TCPSite(runner, cfg["bind"], cfg["port"]).start()
        host, port = runner.addresses[0][:2]

        def publish(name, doc):
            file = job / (name + ".tmp")
            file.write_text(json.dumps(doc), encoding="utf8")
            file.replace(job / (name + ".json"))

        publish(
            "ready",
            dict(
                role="node",
                url=f"http://{host}:{port}/",
                slots=cfg["slots"],
                session=job.name,
                revision=revision,
                version=VERSION,
            ),
        )
        while not (job / "stop").is_file():
            try:
                publish(
                    "metrics",
                    dict(timestamp=time.time(), batches=served, simulations=list(sessions.values())),
                )
            except PermissionError:
                pass
            await asyncio.sleep(0.25)
    finally:
        closing = True
        await asyncio.gather(*(ws.close(code=1001) for ws in list(sessions)), return_exceptions=True)
        await runner.cleanup()


if __name__ == "__main__":
    job = Path(sys.argv[1])
    try:
        asyncio.run(serve(job, json.loads((job / "config.json").read_text(encoding="utf8"))))
    finally:
        (job / "closed").touch()
