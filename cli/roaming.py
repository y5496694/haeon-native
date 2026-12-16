"""Authoritative cross-world ownership, direct requests and spatial portals."""

import asyncio
import hashlib
import json
import math
import re
import sqlite3
import uuid
from pathlib import Path

from spec import Invalid, check, require


def portals(file, shards):
    if not file:
        return []
    rows = json.loads(Path(file).read_text(encoding="utf8"))
    require(type(rows) is list and len(rows) <= 1024, "Expected at most 1024 portals")
    seen = set()
    for p in rows:
        require(
            type(p) is dict and set(p) == {"id", "source", "to", "at", "radius", "arrival"},
            "Invalid portal fields",
        )
        check(p["id"], "id")
        require(p["id"] not in seen, "Duplicate portal")
        seen.add(p["id"])
        for k in ("source", "to"):
            require(type(p[k]) is int and 0 <= p[k] < shards, "Invalid portal shard")
        require(p["source"] != p["to"], "Portal must cross worlds")
        check(p["at"], "v3")
        check(p["arrival"], "v3")
        check(p["radius"], "pos")
    for p in rows:
        for q in rows:
            if q["source"] == p["to"]:
                require(
                    math.dist(p["arrival"], q["at"]) > q["radius"],
                    "Arrival would immediately enter another portal",
                )
    return rows


def profile_id(revision, token):
    return hashlib.sha256((revision + "0" + token).encode()).hexdigest()[:24]


class Realm:
    def __init__(self, rooms, store, gates):
        self.rooms = rooms
        self.store = store
        self.moves = asyncio.Lock()
        self.routes = {r.index: [p for p in gates if p["source"] == r.index] for r in rooms}
        self.jobs = {}
        self.last_error = None
        self.moved = 0

    def active(self, uid):
        return next((r for r in self.rooms if uid in r.users), None)

    def route(self, uid, default):
        active = self.active(uid)
        if active:
            return active
        index = self.store.location(uid)
        return self.rooms[index] if index is not None else default

    def observe(self, room, roster, tracked):
        routes = self.routes[room.index]
        if not routes:
            return
        for uid in tracked:
            if uid in self.jobs or uid not in room.users:
                continue
            pos = roster.player(roster.index[uid])["at"]
            for gate in routes:
                if (
                    math.dist(pos, gate["at"]) <= gate["radius"]
                    and len(self.rooms[gate["to"]].users) < self.rooms[gate["to"]].limit
                ):
                    self.jobs[uid] = asyncio.create_task(self.enter(uid, gate))
                    break

    async def enter(self, uid, gate):
        try:
            await self.command(
                dict(
                    id=uid,
                    source=gate["source"],
                    to=gate["to"],
                    arrival=gate["arrival"],
                    request="gate_" + uuid.uuid4().hex,
                ),
                gate,
            )
        except (Invalid, ValueError, sqlite3.Error) as exc:
            self.last_error = str(exc)
        finally:
            self.jobs.pop(uid, None)

    async def command(self, doc, gate=None):
        if doc.get("list"):
            async with self.moves:
                return dict(
                    worlds=[
                        dict(
                            shard=r.index,
                            frame=r.last_frame,
                            players=sorted(
                                k for k, u in r.users.items() if u["persistent"] and u["joined"]
                            ),
                        )
                        for r in self.rooms
                    ]
                )
        uid = doc["id"]
        members = doc.get("party", [uid])
        require(
            type(members) is list
            and 1 <= len(members) <= 512
            and members[0] == uid
            and all(type(k) is str and re.fullmatch("[a-f0-9]{24}", k) for k in members)
            and len(set(members)) == len(members),
            "Expected 1..512 unique persistent player ids",
        )
        async with self.moves:
            if doc.get("to") is None:
                shard = self.store.location(uid)
                require(shard is not None, "No checkpointed persistent profile")
                state = self.store.peer(shard, uid)
                return dict(
                    id=uid,
                    shard=shard,
                    online=self.active(uid) is not None,
                    at=state["at"],
                    look=state["look"],
                    ack=state["ack"],
                )
            source, target = doc["source"], doc["to"]
            require(
                all(type(i) is int and 0 <= i < len(self.rooms) for i in (source, target))
                and source != target,
                "Expected different source and destination shards",
            )
            check(doc["request"], "id")
            if doc.get("arrival") is not None:
                check(doc["arrival"], "v3")
            signature = json.dumps(doc, sort_keys=True, allow_nan=False)
            prior = self.store.receipt(doc["request"], signature)
            if prior:
                return prior
            src, dst = self.rooms[source], self.rooms[target]
            async with src.tick_lock, dst.tick_lock, self.store.write_lock:
                states = {k: self.store.peer(source, k) for k in members}
                require(all(states.values()), "Profile is not in the specified source world")
                state = states[uid]
                if gate:
                    require(
                        uid in src.users and math.dist(state["at"], gate["at"]) <= gate["radius"],
                        "Left portal",
                    )
                active = [src.users[k] for k in members if k in src.users]
                require(all(u["joined"] and u["persistent"] for u in active), "Player is still connecting")
                require(len(dst.users) + max(1, len(active)) <= dst.limit, "Destination full")
                require(dst.sim.alive() and not (dst.sim.save or {}).get("won"), "Destination unavailable")
                origin = state["at"]
                for record in states.values():
                    if doc.get("arrival") is not None:
                        at = [
                            target_pos + (here - base)
                            for target_pos, here, base in zip(
                                doc["arrival"], record["at"], origin, strict=True
                            )
                        ]
                        check(at, "v3")
                        record.update(at=at, velocity=[0, 0, 0], grounded=False)
                    record.update(inside={}, prompt="", spawn=record["at"])
                result = dict(
                    id=uid,
                    members=members,
                    source=source,
                    to=target,
                    request=doc["request"],
                    at=state["at"],
                    ack=state["ack"],
                    source_frame=src.last_frame,
                    destination_frame=dst.last_frame,
                    portal=gate["id"] if gate else None,
                    replayed=False,
                )
                await asyncio.to_thread(self.store.transfer, states, result, signature)
                # A disconnect while SQLite is writing removes the source socket.
                # Its next login will resolve the committed destination instead.
                for player, record in states.items():
                    user = src.users.pop(player, None)
                    if user:
                        user["restore"] = record
                        dst.users[player] = user
                        src.delivery.transfer(player, source, target)
                self.moved += len(states)
                return result

    async def requests(self, job):
        for file in list(job.glob("travel-*.request"))[:32]:
            try:
                doc = json.loads(file.read_text(encoding="utf8"))
                result = dict(success=True, result=await self.command(doc))
            except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
                result = dict(success=False, error=str(exc))
            tmp = file.with_suffix(".tmp")
            tmp.write_text(json.dumps(result, allow_nan=False), encoding="utf8")
            tmp.replace(file.with_suffix(".reply"))
            file.unlink(missing_ok=True)

    def stats(self):
        return dict(transfers=self.moved, portal_tasks=len(self.jobs), last_error=self.last_error)
