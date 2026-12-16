"""Keep the delivery tier alive while replacing a local world coordinator."""

import asyncio
import json
import multiprocessing as mp
import secrets
import socket
import struct
import sys
import time
from collections import deque
from pathlib import Path

import replication
import room
from aiohttp import web
from gateway import Bridge, Channel, Gateways, Remote, encode
from spec import require


class Uplink(Gateways):
    """One private gateway bridge to the long-lived socket owner."""

    def __init__(self, channel, links):
        super().__init__({}, None)
        self.channel = channel
        self.links = links

    async def activate(self, hub, info):
        restored = {}
        for uid, (shard, link, persistent) in self.links.items():
            r = hub.rooms[shard]
            if hub.realm and persistent:
                r = hub.realm.route(uid, r)
            saved = r.store.peer(r.index, uid) if persistent else r.store.temporary(r.index, uid)
            same = saved and saved.get("_link") == link
            if not persistent and not same:
                saved = None
            ack = saved["ack"] if same else 0
            r.users[uid] = dict(
                input={"seq": ack},
                last=0,
                ws=True,
                joined=False,
                restore=saved,
                persistent=persistent,
                link=link,
            )
            restored[uid] = (r.index, ack)
        self.links.clear()
        bridge = Bridge(self.channel, None, hub)
        self.workers.append(bridge)
        self.channel.send(dict(info=info, restored=restored, repaired=hub.rooms[0].store.repaired))
        # Begin the first tick only after every still-connected player has rejoined.
        await asyncio.wait_for(bridge.ready.wait(), 15)
        self.check()

    async def close(self):
        for bridge in self.workers:
            bridge.task.cancel()
            await asyncio.gather(bridge.task, return_exceptions=True)
        self.channel.close()


async def run_child(job, pipe):
    channel = Channel(*await asyncio.open_connection(sock=pipe))
    try:
        channel.send({"standby": True})
        try:
            activation, _ = await channel.receive()
        except (ConnectionError, asyncio.IncompleteReadError):
            return
        await room.run(job, activation["config"], Uplink(channel, activation["links"]))
    finally:
        channel.close()


def worker(job, pipe):
    # The loop and SQLite worker interleave sub-millisecond input / output bursts.
    sys.setswitchinterval(0.001)
    asyncio.run(run_child(job, pipe))


class Slot:
    def __init__(self, job):
        parent, child = socket.socketpair()
        try:
            self.proc = mp.get_context("spawn").Process(target=worker, args=(job, child), daemon=True)
            self.proc.start()
        finally:
            child.close()
        self.pipe = parent
        self.channel = None

    async def warm(self):
        self.channel = Channel(*await asyncio.open_connection(sock=self.pipe))
        ready, _ = await asyncio.wait_for(self.channel.receive(), 25)
        require(ready.get("standby"), "Expected coordinator standby")

    async def finish(self, graceful=False):
        if not graceful and self.channel:
            self.channel.close()
        if not self.channel:
            self.pipe.close()
        await asyncio.to_thread(self.proc.join, 9 if graceful else 2)
        if self.proc.is_alive():
            self.proc.terminate()
            await asyncio.to_thread(self.proc.join, 5)
        require(not self.proc.is_alive(), "Old coordinator has not exited")
        if self.channel:
            self.channel.close()
        code = self.proc.exitcode
        self.proc.close()
        return code


class Sessions:
    """WS identity, monotonic input and pending RPC ownership outlive the writer."""

    def __init__(self, cfg):
        self.delivery = Gateways(cfg, self)
        self.online = asyncio.Event()
        self.links = {}
        self.remote = None
        self.reader = None
        self.epoch = secrets.token_hex(16)

    async def rpc(self, op, *args):
        for attempt in range(2):
            try:
                await asyncio.wait_for(self.online.wait(), 9)
            except TimeoutError:
                raise web.HTTPServiceUnavailable()
            remote = self.remote
            if not self.online.is_set():
                continue
            try:
                result = await remote.call(op, *args)
            except (ConnectionError, web.HTTPServiceUnavailable):
                if remote.closed or remote is not self.remote or not self.online.is_set():
                    continue
                raise
            if op != "reserve" or (remote is self.remote and self.online.is_set()):
                return result
        raise web.HTTPServiceUnavailable()

    async def reserve(self, shard, token, persistent):
        link = secrets.token_hex(16)
        hello = await self.rpc("reserve", shard, token, persistent, link)
        self.links[hello["id"]] = dict(
            shard=hello["shard"], link=link, persistent=persistent, joined=False, events=deque(), held=None
        )
        return hello

    async def native(self, *args):
        return await self.rpc("native", *args, self.epoch + "." + secrets.token_hex(16))

    async def config(self):
        return await self.rpc("config")

    def join(self, shard, uid):
        entry = self.links[uid]
        entry["joined"] = True
        if self.online.is_set():
            self.remote.join(entry["shard"], uid)

    def leave(self, shard, uid):
        entry = self.links.pop(uid, None)
        if entry and self.online.is_set():
            self.remote.leave(entry["shard"], uid)

    def input(self, shard, uid, event):
        entry = self.links.get(uid)
        if not entry:
            return
        queue = entry["events"]
        if len(queue) >= 512:
            # The other sessions sharing a gateway must remain online.
            if not entry.get("closing"):
                entry["closing"] = True
                if self.delivery.local:
                    self.delivery.local.disconnect(entry["shard"], uid)
                for worker in self.delivery.workers:
                    worker.channel.send(dict(op="disconnect", shard=entry["shard"], uid=uid))
            return
        queue.append(event.copy())
        entry["held"] = (
            time.monotonic(),
            {k: v for k, v in event.items() if k in ("seq", "move", "look", "sprint")},
        )
        if self.online.is_set():
            self.remote.input(entry["shard"], uid, event)

    def transfer(self, uid, source, target):
        if uid in self.links:
            self.links[uid]["shard"] = target
        self.delivery.transfer(uid, source, target)

    @staticmethod
    def trim(entry, ack):
        queue = entry["events"]
        before = len(queue)
        while queue and queue[0]["seq"] <= ack:
            queue.popleft()
        return before - len(queue)

    def forward(self, index, doc, raw, count, filtered):
        for offset in range(0, count * replication.PLAYER.size, replication.PLAYER.size):
            key, ack = struct.unpack_from("<12sI", raw, offset)
            link = self.links.get(key.hex())
            if link and link["shard"] == index and link["events"]:
                self.trim(link, ack)
        if self.delivery.workers:
            # Preserve the encoded visibility lists. Only their final recipients need to parse them.
            packet = dict(shard=index, count=count, filtered=filtered, world=doc)
            for worker in self.delivery.workers:
                worker.publish(index, packet, raw)
        else:
            self.delivery.local.forward(index, doc, raw, count, filtered)
        stats = self.delivery.stats(index)
        return {
            k: sum(s.get(k, 0) for s in stats)
            for k in ("clients", "coalesced", "packets", "bytes", "idle_skipped")
        }

    async def listen(self, remote):
        try:
            await remote.read(self)
        finally:
            self.online.clear()
            remote.abort()

    async def detach(self):
        self.online.clear()
        if self.reader:
            self.reader.cancel()
            await asyncio.gather(self.reader, return_exceptions=True)
            self.remote.abort()
            self.reader = None

    async def attach(self, slot, cfg):
        links = {k: (v["shard"], v["link"], v["persistent"]) for k, v in self.links.items()}
        slot.channel.send(dict(config=cfg, links=links))
        data, _ = await asyncio.wait_for(slot.channel.receive(), 40)
        self.remote = remote = Remote(slot.channel)
        resumed = deduplicated = replayed = 0
        for uid, (shard, ack) in data["restored"].items():
            entry = self.links.get(uid)
            if not entry:
                remote.leave(shard, uid)
                continue
            if entry["shard"] != shard:
                self.transfer(uid, entry["shard"], shard)
            if entry["joined"]:
                resumed += 1
                remote.join(shard, uid)
            deduplicated += self.trim(entry, ack)
            pending = entry["events"]
            if pending:
                for event in pending:
                    remote.input(shard, uid, event.copy())
                    replayed += 1
            elif entry["held"] and time.monotonic() - entry["held"][0] < 0.45:
                # Acknowledged jump/use/button edges must not fire a second time.
                remote.input(shard, uid, entry["held"][1].copy())
        remote.flush()
        self.reader = asyncio.create_task(self.listen(remote))
        self.online.set()
        return data["info"], dict(
            resumed=resumed, deduplicated=deduplicated, replayed=replayed, repaired=data["repaired"]
        )


async def publish(path, doc):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(encode(doc), encoding="utf8")
    for attempt in range(20):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            await asyncio.sleep(0.01)
    tmp.replace(path)


async def supervise(job):
    cfg = json.loads((job / "config.json").read_text(encoding="utf8"))
    front = Sessions(cfg)
    active = idle = None
    failures = deque()
    switches = 0
    try:
        active = Slot(job)
        idle = Slot(job)
        await asyncio.gather(active.warm(), idle.warm())
        info, restored = await front.attach(active, cfg)
        host, port = await front.delivery.start()
        status = dict(
            active="primary",
            pid=active.proc.pid,
            standby_pid=idle.proc.pid,
            switches=0,
            reason="startup",
            last_ms=0,
            **restored,
        )
        await publish(job / "standby.json", status)
        await publish(job / "ready.json", dict(info, url=f"http://{host}:{port}/"))
        while not (job / "stop").exists():
            await asyncio.sleep(0.04)
            front.delivery.check()
            if (job / "stop").exists():
                break
            request = next(job.glob("switch-*.request"), None)
            failed = front.reader.done() or not active.proc.is_alive()
            if not idle.proc.is_alive():
                await idle.finish()
                idle = Slot(job)
                await idle.warm()
                status["standby_pid"] = idle.proc.pid
                await publish(job / "standby.json", status)
            if not request and not failed:
                continue
            start = time.monotonic()
            if failed:
                while failures and start - failures[0] > 60:
                    failures.popleft()
                require(len(failures) < 3, "Coordinator restart limit reached")
                failures.append(start)
            front.online.clear()
            retire = job / "retire"
            if not failed:
                retire.touch()
            previous = active.proc.pid
            code = await active.finish(graceful=not failed)
            active = None
            await front.detach()
            retire.unlink(missing_ok=True)
            # Do not activate a second writer until OS process exit is confirmed.
            active, idle = idle, None
            cfg["store"], cfg["mirror"] = cfg["mirror"], cfg["store"]
            cfg["failover_round"] = 0
            switches += 1
            _, restored = await front.attach(active, cfg)
            elapsed = round(1000 * (time.monotonic() - start), 3)
            idle = Slot(job)
            await idle.warm()
            status = dict(
                active="mirror" if switches % 2 else "primary",
                pid=active.proc.pid,
                previous_pid=previous,
                standby_pid=idle.proc.pid,
                switches=switches,
                reason="exit" if failed or code else "planned",
                exit_code=code,
                last_ms=elapsed,
                **restored,
            )
            await publish(job / "standby.json", status)
            if request:
                await publish(request.with_suffix(".reply"), status)
                request.unlink(missing_ok=True)
    finally:
        (job / "stop").touch()
        front.online.clear()
        try:
            if active is not None:
                await active.finish(graceful=True)
        finally:
            await front.detach()
            if idle is not None:
                await idle.finish()
            await front.delivery.close()


if __name__ == "__main__":
    job = Path(sys.argv[1])
    try:
        asyncio.run(supervise(job))
    finally:
        (job / "closed").touch()
