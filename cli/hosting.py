"""Supervise a single C++ world. Retain only the last accepted frame and current input."""

import asyncio
import json
import sys
import time
from collections import deque
from pathlib import Path

from spec import require

EXE = (
    Path(__file__).resolve().parents[1]
    / "bin"
    / ("HaeonHost.exe" if sys.platform == "win32" else "HaeonHost")
)


class Simulation:
    def __init__(self, root, shard, revision, limit, fail_round=0):
        self.root = root
        self.index = shard
        self.revision = revision
        self.proc = None
        self.limit = limit
        self.fail_round = fail_round
        self.save = None
        self.roster = None
        self.sessions = {}
        self.slots = {}
        self.events = deque()
        self.restarts = 0
        self.last_ms = 0
        self.running = False
        self.resumed = 0
        self.probe = None

    async def start(self, job, saved):
        self.job = job
        self.save = json.loads(saved) if saved else None
        await self.spawn()

    async def spawn(self):
        path = self.job / f"restore-{self.index}.json"
        args = []
        if self.save is not None:
            path.write_text(json.dumps(self.save, ensure_ascii=False, allow_nan=False), encoding="utf8")
            args = [str(path)]
        try:
            self.proc = await asyncio.create_subprocess_exec(
                str(EXE),
                str(self.root),
                *args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                limit=8 * 1024 * 1024,
            )
            line = await asyncio.wait_for(self.proc.stdout.readline(), 30)
            require(
                line and json.loads(line).get("revision") == self.revision,
                "Host failed to restore the game",
            )
            self.running = True
        finally:
            path.unlink(missing_ok=True)

    async def close(self, force=False):
        self.running = False
        proc = self.proc
        if proc is None:
            return
        if proc.returncode is None:
            proc.stdin.close()
            if force:
                try:
                    proc.terminate()
                except ProcessLookupError:
                    pass
            # A failed reader may still have unwritten bytes in the output pipe.
            try:
                await asyncio.wait_for(proc.communicate(), 3)
            except (TimeoutError, BrokenPipeError, ConnectionError):
                if proc.returncode is None:
                    try:
                        proc.kill()
                    except ProcessLookupError:
                        pass
                await proc.wait()
        self.proc = None

    def remember(self, world, private, roster, sessions):
        self.slots = dict(zip(roster.ids, private.pop("hostSlots", [])))
        self.save = {**world, **private}
        self.roster = roster
        self.sessions = sessions

    async def exchange(self, command):
        self.proc.stdin.write(
            (
                json.dumps(command, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n"
            ).encode()
        )
        await self.proc.stdin.drain()
        line = await self.proc.stdout.readline()
        if not line or not line.endswith(b"\n"):
            raise EOFError("Host closed the control stream")
        data = json.loads(line)
        # Explicit engine errors must surface. Repeating an invalid batch cannot repair it.
        require("error" not in data, "Simulation rejected the batch: " + str(data.get("error", "")))
        size = data.pop("bytes")
        require(0 <= size <= 8388608, "Excessive host roster")
        return data, await self.proc.stdout.readexactly(size)

    def alive(self):
        return self.proc is not None and self.proc.returncode is None

    async def advance(self, command, sessions):
        clock = time.monotonic
        started = None
        original = None
        while True:
            try:
                if not self.alive():
                    raise EOFError("Simulation exited")
                reply, raw = await asyncio.wait_for(self.exchange(command), 10)
                if self.fail_round and any(
                    v["seq"] >= self.fail_round for v in command["players"].values()
                ):
                    # Disposable loadtest only. No reply has been committed or sent.
                    self.fail_round = 0
                    original = (reply["world"], raw)
                    await self.close(force=True)
                    raise EOFError("Exercise post-step failure")
                if started is not None:
                    self.last_ms = round((clock() - started) * 1000, 3)
                    self.running = True
                if original:
                    old, records = original
                    world = reply["world"]
                    self.probe = dict(
                        frame=world["frame"],
                        players=len(sessions),
                        same_frame=old["frame"] == world["frame"],
                        same_state=old["state"] == world["state"],
                        same_roster=records == raw,
                        same_bodies=old["bodies"] == world["bodies"],
                    )
                return reply, raw
            except (EOFError, ConnectionError, TimeoutError, OSError):
                now = clock()
                if started is None:
                    started = now
                while self.events and now - self.events[0] > 60:
                    self.events.popleft()
                require(
                    len(self.events) < self.limit, f"Shard {self.index} reached its process restart limit"
                )
                self.events.append(now)
                self.restarts += 1
                await self.close(force=True)
                # New connections in this batch may already have an explicit disk restore.
                # Restore transient and persistent players only from the same connected session.
                restore = command["restore"].copy()
                slots = {}
                if self.roster:
                    for uid, user in sessions.items():
                        if uid not in restore and self.sessions.get(uid) is user:
                            restore[uid] = self.roster.checkpoint(uid)
                            if uid in self.slots:
                                slots[uid] = self.slots[uid]
                self.resumed = len(slots)
                command = {**command, "restore": restore, "slots": slots}
                if len(self.events) > 1:
                    await asyncio.sleep(min(1.0, 0.1 * len(self.events)))
                try:
                    await self.spawn()
                except (EOFError, ConnectionError, TimeoutError, OSError):
                    # An unreachable simulation fleet must still obey the restart budget.
                    continue

    def metrics(self):
        return dict(
            restarts=self.restarts,
            restart_limit=self.limit,
            last_recovery_ms=self.last_ms,
            resumed_sessions=self.resumed,
            probe=self.probe,
        )
