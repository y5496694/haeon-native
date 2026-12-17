"""Haeon • JSON-first project compiler, player and agent control surface."""

import argparse
import contextlib
import copy
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from spec import (
    FORMATS,
    VERSION,
    Invalid,
    check,
    compile_project,
    file_hash,
    inspect_asset,
    require,
    schema,
)
from terrain import bake, cached, highlands

HOME = Path(__file__).resolve().parents[1]
BIN = HOME / "bin"
EXE = BIN / "Haeon.exe"


def decode(text):
    def reject(x):
        raise Invalid("Non-finite number " + x)

    def unique(pairs):
        out = {}
        for k, v in pairs:
            require(k not in out, "Duplicate JSON key " + k)
            out[k] = v
        return out

    return json.loads(text.lstrip("\ufeff"), parse_constant=reject, object_pairs_hook=unique)


def read(path):
    return decode(Path(path).read_text(encoding="utf-8-sig"))


def data(value):
    if not isinstance(value, str):
        return value
    if value == "-":
        return decode(sys.stdin.read())
    if value.startswith("@"):
        return read(value[1:])
    return decode(value)


def dump(value, pretty=False):
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        indent=2 if pretty else None,
        separators=None if pretty else (",", ":"),
    )


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name("." + path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        temp.write_text(dump(value, True) + "\n", encoding="utf-8")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


@contextlib.contextmanager
def lock(root):
    parent = root / ".haeon"
    parent.mkdir(exist_ok=True)
    path = parent / "edit.lock"
    try:
        f = path.open("x")
    except FileExistsError:
        raise Invalid("Project is being edited. Check " + str(path))
    try:
        with f:
            f.write(str(os.getpid()))
            f.flush()
            yield
    finally:
        path.unlink(missing_ok=True)


def parts(pointer):
    require(
        isinstance(pointer, str) and (pointer == "" or pointer.startswith("/")), "Expected a JSON Pointer"
    )
    return [k.replace("~1", "/").replace("~0", "~") for k in pointer.split("/")[1:]]


def index(obj, k, insert=False):
    if isinstance(obj, dict):
        return k
    require(isinstance(obj, list), "Cannot traverse scalar at " + k)
    if k == "-" and insert:
        return len(obj)
    require(k.isdecimal() and str(int(k)) == k and int(k) < len(obj) + int(insert), "Bad list index " + k)
    return int(k)


def find(obj, pointer):
    for k in parts(pointer):
        obj = obj[index(obj, k)]
    return obj


def patch(obj, ops):
    require(isinstance(ops, list) and ops, "Expected a non-empty JSON Patch array")
    obj = copy.deepcopy(obj)
    for n, a in enumerate(ops):
        require(isinstance(a, dict) and "path" in a and "op" in a, f"Invalid patch operation {n}")
        op, p = a["op"], a["path"]
        if op == "test":
            require(find(obj, p) == a["value"], "Test failed " + p)
            continue
        require(
            op in ("add", "remove", "replace", "move", "copy"),
            "Unsupported JSON Patch operation " + str(op),
        )
        if op in ("move", "copy"):
            val = copy.deepcopy(find(obj, a["from"]))
            if op == "move":
                require(not p.startswith(a["from"] + "/"), "Cannot move inside itself")
                obj = patch(obj, [{"op": "remove", "path": a["from"]}])
            op = "add"
        elif op != "remove":
            val = a["value"]
        if p == "":
            require(op != "remove", "Cannot remove project root")
            obj = val
            continue
        keys = parts(p)
        parent = obj
        for k in keys[:-1]:
            parent = parent[index(parent, k)]
        k = index(parent, keys[-1], op == "add")
        if op != "add" and isinstance(parent, dict):
            require(k in parent, "Missing " + p)
        if op == "remove":
            del parent[k]
        elif isinstance(parent, list) and op == "add":
            parent.insert(k, val)
        else:
            parent[k] = val
    return obj


def blank(title):
    return {
        "format": 1,
        "title": title,
        "world": {"spawn": [0, 0.06, 6], "look": [-8, 0]},
        "hud": {"objective": "Explore"},
        "materials": {"slate": {"style": "stone", "color": "#707e85"}},
        "assets": {},
        "prefabs": {},
        "state": {},
        "rules": {},
        "cells": {},
        "entities": {
            "ground": {
                "kind": "box",
                "size": [32, 1, 32],
                "at": [0, -0.5, 0],
                "mat": "slate",
                "body": "static",
            }
        },
    }


def info(game, refs):
    return dict(
        title=game["title"],
        revision=game["revision"],
        entities=len(game["entities"]) + sum(len(c["entities"]) for c in game["cells"].values()),
        cells=len(game["cells"]),
        rules=len(game["rules"]),
        materials=len(game["materials"]),
        assets=refs,
    )


def package(root, game, dest, quality, refs):
    require(not dest.exists(), "Build destination already exists. Use a new folder.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".haeon-build-", dir=dest.parent))
    try:
        shutil.copyfile(EXE, tmp / EXE.name)
        for k, rel in game["assets"].items():
            out = tmp / "game" / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / rel, out)
            require(file_hash(out) == refs[k]["sha256"], "Asset changed during build")
        write(tmp / "game/game.json", {**bake(game, tmp / "game"), "quality": quality})
        hashes = {p.relative_to(tmp).as_posix(): file_hash(p) for p in tmp.rglob("*") if p.is_file()}
        write(tmp / "manifest.json", {"version": VERSION, "revision": game["revision"], "sha256": hashes})
        tmp.rename(dest)
        return dict(executable=str(dest / EXE.name), files=len(hashes), revision=game["revision"])
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)


def check_save(s, game):
    require(isinstance(s, dict) and s.get("revision") == game["revision"], "Save revision mismatch")
    for k, t in dict(
        frame="int",
        at="v3",
        look="v2",
        spawn="v3",
        velocity="v3",
        objective="str",
        state="state",
        won="bool",
    ).items():
        if k == "state" and game.get("world", {}).get("afterglow") and isinstance(s[k], dict):
            # Only the four runtime transforms have vector-valued state.
            scalar = s[k].copy()
            for name in ("goal", "car", "entryPoint", "patrol"):
                if name in scalar:
                    check(scalar.pop(name), "v3", "save.state." + name)
            check(scalar, t, "save.state")
        else:
            check(s[k], t, "save." + k)
    for k in ["inside", "hidden", "fired", "bodies"]:
        require(isinstance(s.get(k), dict), "Invalid save." + k)
    for b in s["bodies"].values():
        for field in ["at", "rot", "linear", "angular"]:
            check(b[field], "v3")


def commands(a, game, base):
    ops = copy.deepcopy(data(a.ops))
    check(ops, "ops", "ops")
    if a.cmd == "record":
        directory = Path(a.out).resolve()
        require(not directory.exists(), "Choose a new frame directory")
        require(any(o["op"] == "step" for o in ops), "Record a route containing step operations")
        require(
            not any(o["op"] in ("capture", "benchmark", "quit") for o in ops),
            "Use step and gameplay operations in a recording",
        )
        directory.mkdir(parents=True)
        stride = 60 // a.fps
        expanded = []
        frame = 0
        sample = 0
        for op in ops:
            if op["op"] != "step":
                expanded.append(op)
                continue
            left = op.get("frames", 1)
            controls = op.copy()
            while left:
                n = min(stride - frame % stride, left)
                expanded.append({**controls, "frames": n})
                controls.pop("buttons", None)
                left -= n
                frame += n
                if not frame % stride:
                    expanded.append(dict(op="capture", path=str(directory / f"frame_{sample:06d}.png")))
                    sample += 1
        if frame % stride:
            expanded.append(dict(op="capture", path=str(directory / f"frame_{sample:06d}.png")))
        ops = expanded
    if a.cmd == "trace":
        action = dict(
            op="trace",
            panorama=a.panorama,
            denoise=not a.raw,
            samples=a.samples,
            bounces=a.bounces,
            path=a.out,
            focus=a.focus,
            aperture=a.aperture,
            seed=a.seed,
        )
        check(action, "op")
        ops.append(action)
    if a.cmd == "capture":
        require(0 <= a.warmup <= 4095, "Use 0..4095 warmup frames")
        ops.append({"op": "capture", "path": a.out, **({"warmup": a.warmup} if a.warmup else {})})
    elif a.cmd == "benchmark":
        check(a.frames, "ticks")
        ops.append({"op": "benchmark", "frames": a.frames})
    if a.load and a.cmd == "send":
        s = read(a.load)
        check_save(s, game)
        ops.insert(0, {"op": "restore", "snapshot": s})
    for op in ops:
        if op["op"] in ("capture", "trace"):
            path = Path(op["path"]).resolve()
            require(path.suffix == ".png", "Capture needs a PNG filename")
            path.parent.mkdir(parents=True, exist_ok=True)
            op["path"] = str(path)
        if op["op"] == "reload":
            path = base / ("reload-" + uuid.uuid4().hex + ".json")
            write(path, game)
            op["source"] = str(path)
        if op["op"] == "sound":
            require(
                op["asset"] in game["assets"]
                and Path(game["assets"][op["asset"]]).suffix.lower() in FORMATS["audio"],
                "No such audio asset",
            )
    return ops


def wait_file(path, timeout, proc=None):
    end = time.monotonic() + timeout
    busy_until = None
    while True:
        try:
            return read(path)
        except FileNotFoundError:
            if proc and proc.poll() is not None and not path.exists():
                raise Invalid("Runtime exited " + str(proc.returncode))
            if time.monotonic() >= end:
                raise Invalid("Timeout waiting for " + path.name)
        except PermissionError:
            # Windows may expose the new name before the rename handle closes.
            # Retry only this read, without submitting the operation twice.
            if busy_until is None:
                busy_until = min(end, time.monotonic() + 1.0)
            if time.monotonic() >= busy_until:
                raise
        time.sleep(0.03)


def run(a, root, game):
    if game:
        game = cached(game, root)
    base = root / ".haeon"
    base.mkdir(exist_ok=True)
    sid = uuid.uuid4().hex
    if a.cmd == "send":
        check(a.session, "id")
        job = base / "sessions" / a.session
        require(
            (job / "ready.json").exists() and not (job / "closed").exists(), "Unknown or closed session"
        )
        reply = job / "out" / (sid + ".json")
        ops = commands(a, game, job)
        write(job / "in" / (str(time.time_ns()) + "-" + sid + ".json"), dict(out=str(reply), ops=ops))
        res = wait_file(reply, a.timeout)
        if a.save and res["ok"]:
            write(Path(a.save), res["snapshot"])
        return res
    live = a.cmd == "live"
    play = a.cmd in ("run", "live")
    job = (base / "sessions" / ("s" + sid)) if live else (base / "jobs" / sid)
    job.mkdir(parents=True)
    source = job / "game.json"
    write(source, game)
    out = job / "out.json"
    log = job / "player.log"
    boot = dict(
        folder=str(root),
        source=str(source),
        out=str(out),
        savefile=str(base / "progress.json"),
        play=play,
        quality=a.quality,
        hud=not a.no_hud,
        driver=a.driver,
        log=str(log),
        mute=a.mute,
    )
    if a.cmd == "run":
        url = endpoint(a)
        require(0 <= a.updates <= 10000 and (not a.updates or url), "--updates requires --connect")
        require(not a.profile or url, "--profile requires --connect")
        if url:
            if a.profile:
                profile = Path(a.profile).resolve()
                profile.parent.mkdir(parents=True, exist_ok=True)
                if not profile.exists():
                    with os.fdopen(
                        os.open(profile, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="ascii"
                    ) as file:
                        file.write(secrets.token_hex(32))
                require(profile.is_file() and profile.stat().st_size == 64, "Invalid profile")
                boot["profile"] = str(profile)
            boot.update(endpoint=url, updates=a.updates)
            if a.updates:
                a.wait = True
    if play:
        boot["ready"] = str(job / "ready.json")
    if live:
        (job / "in").mkdir()
        (job / "out").mkdir()
        boot.update(session=str(job), paused=not a.resume)
    if a.load:
        s = read(a.load)
        check_save(s, game)
        boot["restore"] = s
    if not play:
        boot["ops"] = commands(a, game, job)
    head = (not play) or (live and a.headless) or bool(boot.get("updates"))
    boot["headless"] = head
    w, h = map(int, a.size.lower().split("x"))
    require(320 <= w <= 7680 and 180 <= h <= 4320, "Invalid resolution")
    boot["resolution"] = [w, h]
    write(job / "request.json", boot)
    cmd = [str(EXE), "--job", str(job / "request.json")]
    env = {**os.environ, "TEMP": str(job), "TMP": str(job)}
    proc = subprocess.Popen(
        cmd,
        cwd=job,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if head else 0,
    )
    try:
        if play:
            res = wait_file(job / "ready.json", a.timeout, proc)
            if not res["ok"]:
                return {**res, "log": str(log)}
            if live:
                return {**res, "session": job.name}
            if not a.wait:
                return res
        rc = proc.wait(timeout=None if play else a.timeout)
        if play and boot.get("endpoint") and out.exists():
            return read(out)
        if play:
            return dict(ok=rc == 0, exit=rc, log=str(log))
        require(out.exists(), "Runtime failed without a report")
        res = read(out)
        if a.cmd == "record" and "results" in res:
            frames = [d for d in res["results"] if isinstance(d, dict) and "png" in d]
            res["results"] = [d for d in res["results"] if not (isinstance(d, dict) and "png" in d)]
            res["recording"] = dict(folder=str(Path(a.out).resolve()), frames=len(frames), fps=a.fps)
        logs = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        if rc or "ERROR:" in logs:
            res.update(ok=False)
            if logs:
                res["log"] = str(log)
            if "ERROR:" in logs:
                res["errors"].append(logs[-1600:])
        if a.save and res["ok"]:
            write(Path(a.save), res["snapshot"])
        if res["ok"]:
            shutil.rmtree(job, ignore_errors=True)
        return res
    except (subprocess.TimeoutExpired, Invalid) as e:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        raise Invalid(str(e) + " | " + str(log)) from e


def endpoint(a):
    import ipaddress
    from urllib.parse import urlsplit

    remote = getattr(a, "connect", None)
    require(remote or not getattr(a, "shard", 0), "--shard needs a game server")
    if not remote:
        return None
    url = urlsplit(remote)
    require(
        remote.startswith(("http://", "https://"))
        and url.port != 0
        and "@" not in url.netloc
        and remote.isascii()
        and not any(c.isspace() or c == "\\" for c in remote),
        "Invalid server origin",
    )
    require(
        url.scheme in ("https", "http")
        and url.hostname
        and not url.username
        and not url.password
        and url.path in ("", "/")
        and not url.query
        and not url.fragment
        and 0 <= a.shard < 128,
        "Use a server origin and shard 0..127",
    )
    if url.scheme == "http":
        require(
            url.hostname == "localhost" or ipaddress.ip_address(url.hostname).is_private,
            "Plain HTTP only for trusted LAN or loopback",
        )
    require(
        getattr(a, "ops", None) is None and not getattr(a, "load", None),
        "Online clients use authoritative state",
    )
    return remote.rstrip("/") + "/input?shard=" + str(a.shard)


def start_service(job, script):
    with (job / "server.log").open("wb") as log:
        proc = subprocess.Popen(
            [sys.executable, "-B", str(HOME / "cli" / script), str(job)],
            cwd=job,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    try:
        return wait_file(job / "ready.json", 55, proc)
    except Exception as e:
        (job / "stop").touch()
        raise Invalid(str(e) + " - check " + str(job / "server.log"))


def dispatch(a):
    cmd = a.cmd
    if cmd == "mocap":
        import mocap

        return mocap.command(a)
    if cmd == "moonroad":
        import moonroad

        return moonroad.command(a)
    if cmd == "bloom":
        import bloom

        return bloom.command(a)
    if cmd == "summon":
        import summon

        return summon.command(a)
    if cmd == "flight":
        import flight

        return flight.command(a, data(a.ops))
    if cmd == "appstore":
        import appstore

        return appstore.command(a)
    if cmd == "narae":
        import narae

        return narae.account(a)
    if cmd == "rebuild-web":
        from webbuild import compile_web

        return compile_web()
    if cmd == "rebuild":
        os.environ.setdefault("VSLANG", "1033")
        build = (
            Path(a.build_dir).resolve()
            if a.build_dir
            else HOME / ("build-host" if a.host_only else "build")
        )
        output = BIN / ("HaeonHost.exe" if os.name == "nt" else "HaeonHost") if a.host_only else EXE
        cmds = [
            [
                "cmake",
                "-S",
                str(HOME),
                "-B",
                str(build),
                "-DHAEON_PLAYER=" + ("OFF" if a.host_only else "ON"),
                "-DCMAKE_BUILD_TYPE=Release",
            ],
            ["cmake", "--build", str(build), "--config", "Release", "--parallel", "4"],
            ["ctest", "--test-dir", str(build), "-C", "Release", "--output-on-failure", "--no-tests=error"],
        ]
        for args in cmds:
            p = subprocess.run(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf8",
                errors="replace",
                timeout=600,
            )
            require(p.returncode == 0, p.stdout[-4500:])
        return dict(
            executable=str(output),
            bytes=output.stat().st_size,
            sha256=file_hash(output),
            tests=p.stdout[-1200:],
        )
    if cmd == "test":
        require(EXE.is_file(), "Build the player with haeon rebuild")
        process = subprocess.run(
            [sys.executable, "-B", str(HOME / "tests/test_engine.py")],
            capture_output=True,
            encoding="utf8",
            errors="replace",
            timeout=600,
        )
        return dict(ok=process.returncode == 0, report=process.stdout + process.stderr)
    if cmd == "gpu":
        require(EXE.is_file(), "Use haeon rebuild on Windows")
        with tempfile.TemporaryDirectory() as folder:
            req = Path(folder) / "query.json"
            out = Path(folder) / "report.json"
            write(req, dict(probe=True, out=str(out)))
            subprocess.run([str(EXE), "--job", str(req)], timeout=40, check=False)
            require(out.is_file(), "GPU probe failed")
            return read(out)
    if cmd == "doctor":
        import importlib.util

        files = {f.name: f.stat().st_size if f.is_file() else 0 for f in [EXE]}
        return dict(
            ok=sys.version_info >= (3, 11) and os.name == "nt" and all(files.values()),
            version=VERSION,
            python=sys.version.split()[0],
            home=str(HOME),
            files=files,
            capabilities={
                "wasm": all((BIN / "web" / n).is_file() for n in ("haeon.js", "haeon.wasm")),
                "server": (BIN / ("HaeonHost.exe" if os.name == "nt" else "HaeonHost")).is_file(),
                "em++": bool(os.environ.get("HAEON_EMXX") or shutil.which("em++")),
                "aiohttp": importlib.util.find_spec("aiohttp") is not None,
                "playwright": importlib.util.find_spec("playwright") is not None,
                "pillow": importlib.util.find_spec("PIL") is not None,
                "androidSdk": bool(os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")),
                "xcode": bool(shutil.which("xcodebuild")),
                "iosExport": (HOME / "mobile/ios/main.mm").exists(),
                "androidExport": (HOME / "mobile/android/Player.java").exists(),
            },
        )
    if cmd == "schema":
        s = schema()
        if a.topic == "ops":
            s["$ref"] = "#/$defs/ops"
        if a.topic == "cli":
            return dict(commands=catalog(), version=VERSION)
        return s
    if cmd == "browser":
        from browser import replay

        require(a.peers in (0, 2, 3, 4), "Use 2 to 4 peers")
        if a.peers:
            require(not data(a.ops) and not a.intro, "Co-op checks use live inputs")
            a.play = True

        server = dispatch(
            argparse.Namespace(
                cmd="serve", project=a.project, players=a.peers, workers=a.workers, port=0, bind="127.0.0.1"
            )
        )
        try:
            return replay(a, data(a.ops), server)
        finally:
            dispatch(argparse.Namespace(cmd="server", session=server["session"], stop=True))
    if cmd == "virtualize":
        from virtual import build

        return build(Path(a.file), Path(a.out), a.leaf)
    if cmd == "storage":
        from storage import inspect_store

        return inspect_store(a.path, a.backup, a.compare, a.expand_profiles, a.player, a.shard)
    if cmd == "loadtest":
        require(not a.store or not Path(a.store).exists(), "Load testing requires a new store")
        require(not a.mirror or not Path(a.mirror).exists(), "Load testing requires a new mirror")
        require(
            0 <= a.failover_round <= a.rounds
            and (not a.failover_round or (a.mirror and not a.fault_round)),
            "Use --failover-round with --mirror and a valid round, separately from --fault-round",
        )
        require(
            0 <= a.fault_round <= a.rounds and (not a.fault_round or a.restarts > 0),
            "Fault round requires a restart allowance and a valid input round",
        )
        require(not a.failover_stage or a.failover_round, "--failover-stage requires --failover-round")
        stage = a.failover_stage or "after"
        require(stage != "between" or a.durability != "sync", "Between-store test requires WAL")
        require(0 <= a.turn_every <= a.rounds, "Use 0..rounds for --turn-every")
        require(
            1 <= a.shards <= 128 and max(2, a.shards) <= a.clients <= min(2048, 512 * a.shards),
            "Use 2..2048 clients, up to 512 per shard",
        )
        import asyncio

        from room import check_reconnect, parallel_load, test_room

        require(
            not a.parallel_shards or (2 <= a.shards <= 8 and a.clients >= 2 * a.shards),
            "--parallel-shards needs 2..8 shards with at least two clients each",
        )

        signal = None
        if a.signal:
            config = read(Path(a.project) / "game.json")
            key, field, value = a.signal
            signal = (key, field, decode(value))
            require(
                key in config.get("bindings", {})
                and field in config["state"]
                and config["state"][field] != signal[2],
                "Use a binding and a changed state value in each world",
            )

        require(not a.reconnect or a.store, "--reconnect requires a new --store")
        tokens = [secrets.token_hex(32) for _ in range(a.clients)] if a.reconnect else None
        config = argparse.Namespace(
            cmd="serve",
            project=a.project,
            players=(a.clients + a.shards - 1) // a.shards,
            workers=a.workers,
            nodes=a.nodes,
            roaming=a.roaming,
            durability=a.durability,
            restarts=a.restarts,
            fault_round=a.fault_round,
            mirror=a.mirror,
            profile_format=a.profile_format,
            body_precision=a.body_precision,
            idle_hz=a.idle_hz,
            failover_round=a.failover_round,
            failover_stage=stage,
            shards=a.shards,
            interest=a.interest,
            hz=a.hz,
            store=a.store,
            port=0,
            bind="127.0.0.1",
        )
        server = dispatch(config)
        try:
            args = (server["url"], a.clients, a.rounds, a.shards, a.interest, signal, tokens, a.turn_every)
            result = parallel_load(*args) if a.parallel_shards else asyncio.run(test_room(*args))
            result["drivers"] = a.shards if a.parallel_shards else 1
            result["hz"] = a.hz
            result["workers"] = a.workers
            result["nodes"] = server.get("nodes", 0)
            result["roaming"] = a.roaming
        finally:
            ended = dispatch(argparse.Namespace(cmd="server", session=server["session"], stop=True))
        result["server"] = ended["metrics"]["shards"]
        result["storage"] = ended["metrics"].get("storage")
        if a.mirror:
            result["coordinator"] = status = ended["coordinator"]
            if a.failover_round:
                require(
                    status["switches"] == 1
                    and status["reason"] == "exit"
                    and status["exit_code"] == 87
                    and status["pid"] != status["previous_pid"]
                    and status["resumed"] == a.clients
                    and status["replayed" if stage == "before" else "deduplicated"] > 0
                    and (stage != "between" or status["repaired"]),
                    "Coordinator did not recover all live connections",
                )
                result["failover_stage"] = stage
                result["failover_round"] = a.failover_round
                config.failover_round = 0
        if a.fault_round:
            probe = result["server"][0]["probe"]
            require(
                probe
                and probe["same_frame"]
                and probe["same_state"]
                and probe["same_roster"]
                and probe["same_bodies"],
                "Simulation replay disagreed with the discarded result",
            )
            result["fault_round"] = a.fault_round
            config.fault_round = 0
        if tokens:
            server = dispatch(config)
            try:
                result["recovery"] = asyncio.run(
                    check_reconnect(server["url"], a.store, tokens, a.shards, signal, a.rounds, a.roaming)
                )
            finally:
                dispatch(argparse.Namespace(cmd="server", session=server["session"], stop=True))
        if a.mirror:
            from storage import inspect_store

            result["comparison"] = inspect_store(a.store, compare=a.mirror)["comparison"]
            require(result["comparison"]["equal"], "Stores diverged")
        return result
    if cmd == "join":
        import asyncio
        from urllib.parse import urlsplit

        if a.profile:
            parsed = urlsplit(a.url)
            import ipaddress

            require(
                parsed.scheme in ("https", "wss")
                or parsed.hostname == "localhost"
                or (parsed.scheme in ("http", "ws") and ipaddress.ip_address(parsed.hostname).is_private),
                "Send private profiles only over TLS or to a trusted private host",
            )

        from room import join

        return asyncio.run(join(a.url, data(a.ops), a.profile, a.shard))
    if cmd == "travel":
        import re

        from roaming import profile_id

        check(a.session, "id")
        job = BIN / "rooms" / a.session
        server = read(job / "ready.json")
        require(server.get("roaming") and not (job / "closed").exists(), "Expected active --roaming server")
        if a.list:
            require(a.to is None, "Use a profile, player or party for transfers")
            doc = dict(list=True)
        elif a.party is not None:
            ids = data(a.party)
            require(
                type(ids) is list
                and 1 <= len(ids) <= 512
                and a.to is not None
                and all(type(k) is str and re.fullmatch("[a-f0-9]{24}", k) for k in ids),
                "Use 1..512 ids with --to",
            )
            doc = dict(id=ids[0], party=ids)
        else:
            if a.profile:
                token = Path(a.profile).read_text(encoding="ascii").strip()
                require(re.fullmatch("[a-f0-9]{64}", token), "Invalid profile")
                uid = profile_id(server["revision"], token)
            else:
                uid = a.player
            require(re.fullmatch("[a-f0-9]{24}", uid), "Expected a persistent player id")
            doc = dict(id=uid)
        if a.to is not None:
            require(a.from_shard is not None, "Supply --from-shard for transfer")
            if a.at is not None:
                check(a.at, "v3")
            check(a.request or "auto", "id")
            doc.update(
                to=a.to, source=a.from_shard, arrival=a.at, request=a.request or "move_" + uuid.uuid4().hex
            )
        else:
            require(a.from_shard is None and a.at is None and a.request is None, "Supply --to for transfer")
        req = job / ("travel-" + uuid.uuid4().hex + ".request")
        reply = req.with_suffix(".reply")
        write(req, doc)
        try:
            response = wait_file(reply, 30)
            require(response["success"], response.get("error", "Travel failed"))
            return response["result"]
        finally:
            req.unlink(missing_ok=True)
            reply.unlink(missing_ok=True)
    if cmd == "server":
        check(a.session, "id")
        job = BIN / "rooms" / a.session
        info_file = read(job / "ready.json")
        checkpoint = None
        if getattr(a, "switch", False):
            require(
                not a.stop
                and not a.checkpoint
                and info_file.get("mirrored")
                and not (job / "closed").exists(),
                "Switch requires an active mirrored server and no other action",
            )
            request = job / ("switch-" + uuid.uuid4().hex + ".request")
            reply = request.with_suffix(".reply")
            request.touch(exist_ok=False)
            try:
                wait_file(reply, 60)
            finally:
                request.unlink(missing_ok=True)
                reply.unlink(missing_ok=True)
        if getattr(a, "checkpoint", False):
            require(
                not a.stop and info_file.get("persistent") and not (job / "closed").exists(),
                "Checkpoint requires an active persistent session without --stop",
            )
            request = job / ("checkpoint-" + uuid.uuid4().hex + ".request")
            reply = request.with_suffix(".reply")
            request.touch(exist_ok=False)
            try:
                checkpoint = wait_file(reply, 12)
            finally:
                request.unlink(missing_ok=True)
                reply.unlink(missing_ok=True)
        if a.stop:
            (job / "stop").touch()
            end = time.monotonic() + (22 if info_file.get("mirrored") else 8)
            while time.monotonic() < end and not (job / "closed").exists():
                time.sleep(0.05)
            require((job / "closed").exists(), "Shutdown not acknowledged")
        metrics = job / "metrics.json"
        return dict(
            **info_file,
            checkpoint=checkpoint,
            coordinator=wait_file(job / "standby.json", 2) if info_file.get("mirrored") else None,
            closed=(job / "closed").exists(),
            metrics=read(metrics) if metrics.exists() else None,
        )
    if cmd in ("serve", "verify", "node"):
        root = Path(a.project).resolve()
        report = read(root / "manifest.json")
        required = (
            {"index.html", "haeon.js", "haeon.wasm", "game.json"}
            if report.get("platform") == "web"
            else {"Haeon.exe", "game/game.json"}
        )
        require(required.issubset(report["sha256"]), "Not a Haeon game manifest")
        for name, expected in report["sha256"].items():
            p = (root / name).resolve()
            require(
                p.is_relative_to(root) and p.is_file() and file_hash(p) == expected,
                "Missing or modified " + name,
            )
        if cmd in ("serve", "node"):
            import importlib.util
            import ipaddress

            require(
                importlib.util.find_spec("aiohttp") is not None,
                "Install requirements-server.txt with Python",
            )
            require(report.get("platform") == "web", "Export with web before hosting")
            if cmd == "node":
                from hosting import EXE as HOST_EXE
                from nodes import key_at

                bind = ipaddress.IPv4Address(a.bind)
                require(
                    bind.is_private
                    and not bind.is_unspecified
                    and 0 <= a.port <= 65535
                    and 1 <= a.slots <= 128,
                    "Use private IPv4, valid port and 1..128 slots",
                )
                require(HOST_EXE.is_file(), "Build HaeonHost first")
                key = Path(a.key).resolve()
                require(not key.is_relative_to(root), "Node key belongs outside the web export")
                key_at(key, create=True)
                job = BIN / "rooms" / ("n" + uuid.uuid4().hex)
                job.mkdir(parents=True)
                write(
                    job / "config.json",
                    dict(root=str(root), key=str(key), bind=str(bind), port=a.port, slots=a.slots),
                )
                return start_service(job, "nodes.py")
            require(0 <= a.port <= 65535 and 0 <= a.players <= 512, "Invalid port or player limit")
            durability = getattr(a, "durability", "periodic")
            require(
                durability == "periodic" or getattr(a, "store", None),
                "--durability wal or sync requires --store",
            )
            workers = getattr(a, "workers", 0)
            require(not workers or a.players, "Workers require multiplayer")
            bind = ipaddress.IPv4Address(a.bind)
            require(bind.is_private or bind.is_loopback, "Use loopback or a private LAN IPv4 address")
            if a.players and not getattr(a, "nodes", None):
                require(
                    (BIN / ("HaeonHost.exe" if os.name == "nt" else "HaeonHost")).is_file(),
                    "Build HaeonHost with rebuild",
                )
            job = BIN / "rooms" / ("r" + uuid.uuid4().hex)
            job.mkdir(parents=True)
            shards = getattr(a, "shards", 1)
            interest = getattr(a, "interest", 0)
            store = str(Path(a.store).resolve()) if getattr(a, "store", None) else None
            require(
                1 <= shards <= 128 and (interest == 0 or 0.001 <= interest <= 1000000),
                "Invalid shard count or interest radius",
            )
            require(
                a.players or (shards == 1 and not store and not interest),
                "Enable multiplayer with --players",
            )
            require(
                not store or not Path(store).is_relative_to(root), "Store must be outside game directory"
            )
            from nodes import inventory
            from roaming import portals

            nodes = inventory(a.nodes, root) if getattr(a, "nodes", None) else []
            roaming = getattr(a, "roaming", False)
            triggers = getattr(a, "portals", None)
            require(not nodes or a.players, "Simulation nodes require --players")
            require(
                not roaming or (store and shards >= 2), "Roaming requires --store and two or more shards"
            )
            require(not triggers or roaming, "Portals require --roaming")
            mirror = None
            if getattr(a, "mirror", None):
                from storage import pair_paths

                require(store and a.players, "Mirroring requires --store and multiplayer")
                mirror = pair_paths(store, a.mirror)[1]
                require(not mirror.is_relative_to(root), "Mirror must be outside game directory")
                mirror = str(mirror)
                durability = "sync" if durability == "sync" else "wal"
            profile_format = getattr(a, "profile_format", None) or ("pages" if mirror else "rows")
            require(profile_format == "rows" or mirror, "Profile pages require --mirror")
            idle_hz = getattr(a, "idle_hz", None)
            if idle_hz is not None:
                require(
                    a.players and idle_hz > 0 and a.hz % idle_hz == 0,
                    "--idle-hz must be a positive divisor of --hz with multiplayer enabled",
                )
            if roaming and durability == "periodic":
                durability = "wal"
            write(
                job / "config.json",
                dict(
                    bind=str(bind),
                    nodes=nodes,
                    roaming=roaming,
                    portals=portals(triggers, shards),
                    workers=workers,
                    durability=durability,
                    restarts=getattr(a, "restarts", 3),
                    fault_round=getattr(a, "fault_round", 0),
                    port=a.port,
                    players=a.players,
                    root=str(root),
                    shards=shards,
                    hz=getattr(a, "hz", 20),
                    store=store,
                    mirror=mirror,
                    profile_format=profile_format,
                    body_precision=getattr(a, "body_precision", None),
                    idle_hz=idle_hz,
                    failover_round=getattr(a, "failover_round", 0),
                    failover_stage=getattr(a, "failover_stage", "after"),
                    interest=interest,
                ),
            )
            return start_service(job, "standby.py" if mirror else "room.py")
        return dict(files=len(report["sha256"]), revision=report["revision"])
    root = Path(a.project).resolve()
    file = root / "project.json"
    if cmd == "init":
        require(
            not root.exists() or (root.is_dir() and not any(root.iterdir())),
            "New project requires an empty directory",
        )
        root.mkdir(parents=True, exist_ok=True)
        if a.template == "highlands":
            raw = highlands(a.side, a.density, a.seed)
        elif a.template in (
            "vesper",
            "foundry",
            "atrium",
            "studio",
            "stride",
            "atelier",
            "glade",
            "harbor",
            "pulse",
            "marea",
            "horizon",
        ):
            example = HOME / "examples" / ("Marea" if a.template == "horizon" else a.template.capitalize())
            raw = read(example / "project.json")
            if (example / "art").exists():
                shutil.copytree(example / "art", root / "art")
            if (example / "assets").exists():
                shutil.copytree(example / "assets", root / "assets")
            for name in ("route.json", "blend.json", "intro.json", "lap.json", "showcase.json", "teaser.json"):
                if (example / name).is_file():
                    shutil.copyfile(example / name, root / name)
        else:
            raw = blank(a.title or root.name)
        if a.title:
            raw["title"] = a.title
        game, refs = compile_project(root, raw)
        write(file, raw)
        return info(game, refs)
    require(file.is_file(), "Missing " + str(file))
    if cmd == "blender" or (cmd == "asset" and Path(a.file).suffix.lower() == ".blend"):
        if a.file:
            require(a.id, "Specify the destination asset id")
            jobs = [(a.id, Path(a.file).resolve(), getattr(a, "collection", ""))]
        else:
            require(
                not a.id and not a.collection,
                "Use blender DIR or blender DIR ID SOURCE [--collection NAME]",
            )
            art = (root / "art").resolve()
            require(art.is_relative_to(root) and art.is_dir(), "Create the project's art/ source folder")
            manifest = art / "blender.json"
            jobs = []
            if manifest.exists():
                require(manifest.resolve().is_relative_to(art), "Manifest outside art/")
                records = read(manifest)
                require(isinstance(records, dict), "Expected a Blender manifest object")
            else:
                records = {p.stem: {"source": p.name} for p in sorted(art.glob("*.blend"))}
            for key, item in records.items():
                require(
                    isinstance(item, dict)
                    and isinstance(item.get("source"), str)
                    and set(item) <= {"source", "collection"},
                    "Invalid Blender entry " + key,
                )
                src = (art / item["source"]).resolve()
                require(src.is_relative_to(art), "Source outside art/")
                jobs.append((key, src, item.get("collection", "")))
        require(jobs, "No Blender sources in art/")
        groups = {}
        for key, src, collection in jobs:
            check(key, "id")
            require(
                isinstance(collection, str) and src.is_file() and src.suffix.lower() == ".blend",
                "Expected Blender source and collection",
            )
            groups.setdefault(src, []).append((key, collection))
        options = sorted(
            Path("C:/Program Files/Blender Foundation").glob("Blender */blender.exe"), reverse=True
        )
        exe = (
            getattr(a, "exe", None)
            or os.getenv("HAEON_BLENDER")
            or shutil.which("blender")
            or next(iter(options), None)
        )
        require(exe, "Set HAEON_BLENDER or --exe to Blender")
        with tempfile.TemporaryDirectory() as tmp:
            outputs = {}
            for src, items in groups.items():
                tasks = []
                for key, collection in items:
                    dest = Path(tmp) / (str(len(outputs)) + ".glb")
                    outputs[key] = dest
                    tasks.append([str(dest), collection])
                jobsfile = Path(tmp) / "exports.json"
                write(jobsfile, tasks)
                result = subprocess.run(
                    [
                        exe,
                        "--background",
                        "--factory-startup",
                        "--disable-autoexec",
                        src,
                        "--python-exit-code",
                        "1",
                        "--python",
                        HOME / "cli/blender_export.py",
                        "--",
                        jobsfile,
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=600,
                )
                require(
                    result.returncode == 0 and all(outputs[key].is_file() for key, _ in items),
                    "Blender export failed " + result.stdout.decode("utf8", "replace")[-1600:],
                )
            imported = copy.copy(a)
            imported.cmd = "asset"
            imported.file = next(iter(outputs.values()))
            imported.imports = outputs
            return dict(dispatch(imported), exported=list(outputs))
    if cmd in ("patch", "asset", "surface", "undo"):
        with lock(root):
            raw = read(file)
            history = root / ".haeon/history"
            if a.rev:
                prev, _ = compile_project(root, raw)
                require(prev["revision"] == a.rev, "Revision conflict")
            if cmd == "patch":
                updated = patch(raw, data(a.changes))
            elif cmd == "surface":
                from surfaces import install

                updated = copy.deepcopy(raw)
                material = install(root, updated, a.id, a.preset, a.resolution, a.seed, a.scale, a.replace)
            elif cmd == "undo":
                backups = sorted(history.glob("*.json"))
                require(backups, "No more history")
                updated = read(backups[-1])
            else:
                updated = copy.deepcopy(raw)
                for key, source in getattr(a, "imports", {a.id: a.file}).items():
                    check(key, "id")
                    src = Path(source).resolve()
                    ext = src.suffix.lower()
                    require(any(ext in v for v in FORMATS.values()), "Unsupported asset")
                    record = inspect_asset(src)
                    dest = root / "assets" / (record["sha256"] + ext)
                    require(dest.resolve().is_relative_to(root), "Asset directory outside project")
                    dest.parent.mkdir(exist_ok=True)
                    if not dest.exists():
                        shutil.copyfile(src, dest)
                    require(file_hash(dest) == record["sha256"], "Asset content mismatch")
                    updated.setdefault("assets", {})[key] = dest.relative_to(root).as_posix()
            game, refs = compile_project(root, updated)
            changed = updated != raw
            if not a.dry_run and (changed or cmd == "undo"):
                if cmd != "undo":
                    write(history / (str(time.time_ns()) + ".json"), raw)
                write(file, updated)
                if cmd == "undo":
                    backups[-1].unlink()
            result = dict(**info(game, refs), changed=changed, committed=not a.dry_run and changed)
            if cmd == "surface":
                result["surface"] = dict(
                    id=a.id, preset=a.preset, seed=a.seed, resolution=a.resolution, material=material
                )
            return result
    if cmd == "send":
        a.ops = data(a.ops)
        # A broken on-disk edit should not strand a preview.
        if not a.load and a.ops == [{"op": "quit"}]:
            return run(a, root, {})
    raw = read(file)
    if cmd == "get" and not a.compiled:
        return dict(value=find(raw, a.pointer))
    game, refs = compile_project(root, raw)
    if cmd == "cook":
        index = cached(game, root).get("paging", {})
        return dict(
            revision=game["revision"],
            tiles=len(index.get("chunks", {})),
            **{k: index[k] for k in ("bytes", "instances", "path") if k in index},
        )
    if cmd == "validate":
        return info(game, refs)
    if cmd == "get":
        return dict(value=find(game, a.pointer))
    if cmd in ("android", "ios"):
        import mobile

        a.endpoint = endpoint(a)
        a.ops = data(a.ops)
        if a.ops is not None:
            check(a.ops, "ops")
        return mobile.package(a, root, game, refs)
    if cmd == "deploy":
        import narae

        return narae.deploy(a, root, game, refs, write)
    if cmd == "html":
        from webbuild import export, single_file

        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "web"
            export(root, game, folder, a.quality, refs, write)
            return single_file(folder, Path(a.out).resolve())
    if cmd == "web":
        from webbuild import export

        return export(root, game, Path(a.out).resolve(), a.quality, refs, write)
    require(EXE.is_file(), "Native player missing. Run haeon rebuild first.")
    if cmd == "build":
        return package(root, game, Path(a.out).resolve(), a.quality, refs)
    return run(a, root, game)


HELP = {
    "mocap": "Search, import, sample and export captured body motion for Blender and Haeon.",
    "moonroad": "Build Haryeon’s pixel platformer or replay its 60 Hz controller.",
    "bloom": "Build Haryeon’s mobile combat game or replay combat inputs.",
    "summon": "Play back and export the Haryeon skeletal animation, summon and award.",
    "flight": "Build, simulate or photograph the Mansung campus flight sample.",
    "appstore": "Inspect, upload or publish a signed APK on the Aiedue App Store.",
    "narae": "Validate the signed-in Narae Bird session or sign in interactively.",
    "deploy": "Publish a game and its results server through Narae Domain.",
    "node": "Start a private simulation worker that hosts C++ worlds for a coordinator.",
    "travel": "Locate or transfer a persistent profile on an active roaming server.",
    "gpu": "List adapters, D3D12 features, shader model and DXR inline support.",
    "android": "Build a native Android GLES APK with the NDK.",
    "ios": "Create a native iOS app, or build with Xcode on macOS.",
    "virtualize": "Cook indexed OBJ triangles into a paged geometry hierarchy.",
    "storage": "Check the world database and create a consistent backup.",
    "loadtest": "Launch a private local room and measure input acknowledgments from multiple agents.",
    "trace": "Offline CPU path tracing. Render the current world to a PNG.",
    "html": "Embed a single-player web game and all assets in one local HTML file.",
    "browser": "Verify a local WebGL export and write a browser screenshot with Playwright.",
    "serve": "Start an HTTP game server. Use --players N to host a shared simulation.",
    "server": "Inspect a local server session or request shutdown.",
    "join": "Drive a multiplayer client with step, state and assert.",
    "rebuild-web": "Compile the C++ core for WebAssembly.",
    "web": "Export an independent WebGL 2 game for desktop or touch browsers.",
    "cook": "Bake immutable spatial page packs and report instance and byte budgets.",
    "rebuild": "Build the native player, shaders and tests with CMake.",
    "test": "Run end-to-end tests against the built native player.",
    "doctor": "Check the bundled runtime, Python, and available target tools.",
    "schema": "Describe CLI, authoring or automation inputs.",
    "rpc": "Process JSON Lines, one {id, argv} per line.",
    "init": "Create a project in an empty directory.",
    "get": "Read the project or a JSON Pointer.",
    "validate": "Compile and validate without launching.",
    "patch": "Apply atomic JSON Patch. Pass a JSON array, @file or - for stdin.",
    "undo": "Restore the previous committed project.",
    "surface": "Generate seamless base color, tangent-space normal and ORM maps and assign them to a material.",
    "blender": "Export Blender source or a collection to GLB and register by content hash.",
    "asset": "Import HVG, GLB, PCM16 WAV, PNG or JPEG by content hash.",
    "simulate": "Run physics and scripted inputs, headless unless rendering is requested.",
    "run": "Launch the interactive game.",
    "record": "Render a replay to a numbered PNG sequence offline.",
    "capture": "Render a scene to PNG, optionally after scripted inputs.",
    "benchmark": "Sample wall-clock frame times with rendering enabled.",
    "live": "Launch a session with local JSON control. Starts paused by default.",
    "send": "Send operations to a live session.",
    "build": "Create a standalone Windows x64 game folder.",
    "verify": "Verify packaged files against the build manifest.",
}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Invalid(message)


def parser():
    p = Parser(prog="haeon", description="HAEON   /   Game engine for agents   " + VERSION)
    sub = p.add_subparsers(dest="cmd", required=True)
    table = {}
    for name, help_ in HELP.items():
        q = sub.add_parser(name, help=help_, description=help_)
        table[name] = q
        add = q.add_argument
        if name == "mocap":
            import mocap

            mocap.arguments(add)
            continue
        if name == "moonroad":
            add("action", choices=["build", "simulate"])
            add("--out")
            add("--stage", type=int, default=1, choices=[1, 2, 3])
            add("--ops", default="[]", help="Simulation input list or @file.json")
            continue
        if name == "bloom":
            add("action", choices=["build","simulate"])
            add("--out")
            add("--ops", default="[]", help="Simulation input list or @file.json")
            continue
        if name == "summon":
            add("action", choices=["build", "capture", "render"])
            add("--out", required=True)
            add("--time", type=float, default=11.4, help="Frame position in seconds, 0..17.5")
            add("--model", action="store_true", help="Orbit view instead of story camera")
            add("--angle", type=float,default=0, help="Model azimuth in degrees")
            add("--elevation", type=float, help="Capture from above (+) or below (-), degrees from the horizontal")
            add("--distance", type=float, help="Capture at this orbit radius in scene units")
            add("--face", action="store_true", help="Follow the head")
            add("--wind", type=float, nargs=3, metavar=("X","Y","Z"), help="World-space wind for capture or render")
            add("--gust", type=float, nargs=3, metavar=("X","Y","Z"), help="Impulse before the captured pose settles")
            add("--advance", type=int, help="Physics-only ticks at the captured pose (0..600)")
            add("--no-physics",action="store_true",help="Draw the base clip with secondary motion disabled")
            add("--hand", choices=("open", "fan"), help="Follow the open hand or the fan grip")
            add("--fps", type=int, choices=(30, 60), default=60)
            add("--width", type=int, choices=(1280,1920), default=1920)
            continue
        if name == "flight":
            add("action", choices=["build", "simulate", "capture"])
            add("--out")
            add("--place", type=int, choices=range(1, 10), default=1)
            add("--ops", default="[]", help="Control array or @route.json")
            add("--dusk", action="store_true")
            continue
        if name == "appstore":
            add(
                "action",
                choices=[
                    "list",
                    "show",
                    "verify",
                    "mine",
                    "inspect",
                    "check",
                    "publish",
                    "login",
                    "logout",
                ],
            )
            add("apk", nargs="?", help="APK file or package name")
            add("--tools", help="Android build-tools directory")
            add("--name")
            add("--description")
            add("--confirm", action="store_true", help="Approve public release")
            add(
                "--pack-login",
                action="store_true",
                help="Use the official CLI session instead of Bird",
            )
            continue
        if name == "narae":
            add("action", choices=["status", "login"], default="status", nargs="?")
            add("--appstore", action="store_true", help="Also sign into the Aiedue App Store on login")
            continue
        if name == "deploy":
            add("project")
            add("--slug", required=True)
            add("--port", type=int)
            add("--workspace", default="Workspace")
            add("--quality", choices=["low", "medium", "high"], default="high")
            add("--neon", action="store_true")
            add("--update", action="store_true")
            mode = q.add_mutually_exclusive_group()
            mode.add_argument("--dry-run", action="store_true")
            mode.add_argument("--stage-only", action="store_true")
            continue
        if name == "schema":
            add("topic", choices=["project", "ops", "cli"], nargs="?", default="project")
        if name == "rebuild":
            add("--build-dir", help="CMake binary directory")
            add(
                "--host-only",
                action="store_true",
                help="Build the portable C++ server and core tests without Direct3D",
            )
        if name in ("gpu", "doctor", "schema", "rpc", "rebuild", "test", "rebuild-web"):
            continue
        if name == "virtualize":
            add("file")
            add("--out", required=True)
            add("--leaf", type=int, default=256)
            continue
        if name == "node":
            add("project", help="Verified web export with the same game revision as the coordinator")
            add(
                "--key",
                required=True,
                help="Private key file outside the game. Creates a new key if absent.",
            )
            add("--bind", default="127.0.0.1")
            add("--port", type=int, default=0)
            add("--slots", type=int, default=8, help="Maximum concurrent simulation processes (1..128)")
            continue
        if name == "travel":
            add("session")
            identity = q.add_mutually_exclusive_group(required=True)
            identity.add_argument("--profile", help="Existing private profile file")
            identity.add_argument("--player", help="Persistent player id")
            identity.add_argument(
                "--party", help="Array of persistent player ids, inline or @file. Transfer all together."
            )
            identity.add_argument(
                "--list", action="store_true", help="List connected persistent player ids per world"
            )
            add("--from-shard", type=int, help="Required source when transferring")
            add("--to", type=int, help="Destination. Omit to locate the player.")
            add(
                "--at",
                type=float,
                nargs=3,
                metavar="XYZ",
                help="Arrival and respawn coordinates. Defaults to current position.",
            )
            add("--request", help="Stable operation id for safe retries")
            continue
        if name == "storage":
            add("path")
            add("--backup")
            add(
                "--expand-profiles",
                action="store_true",
                help="Expand active profile pages into individual rows in the new backup only",
            )
            add("--player", help="Look up a stored player ID, including active page data")
            add("--shard", type=int, help="World index for ambiguous stored player IDs")
            add("--compare", help="Check both databases and compare logical row hashes")
            continue
        if name in ("serve", "loadtest", "browser"):
            add(
                "--workers",
                type=int,
                choices=list(range(9)),
                default=0,
                help="Independent socket workers (0 for in-process delivery)",
            )
        if name in ("serve", "loadtest"):
            add(
                "--idle-hz",
                type=int,
                help="Idle WebSocket refresh rate. Use a divisor of --hz. New input acknowledgments and game events bypass it.",
            )
            add(
                "--body-precision",
                type=int,
                choices=list(range(2, 7)),
                help="Round replicated rigid-body vectors to 2..6 decimals. Default retains full precision. Simulation and saves are unchanged.",
            )
            add("--interest", type=float, default=0)
            add("--shards", type=int, default=1)
            add(
                "--hz",
                choices=[10, 12, 15, 20],
                type=int,
                default=20,
                help="Authoritative snapshots per second",
            )
            add("--store")
            add(
                "--profile-format",
                choices=["pages", "rows"],
                help="Use packed active profile pages with --mirror (default) or write individual JSON rows on every save.",
            )
            add(
                "--mirror",
                help="Second SQLite store and a local standby coordinator. Uses wal by default, or specify sync for full flushes.",
            )
            add(
                "--restarts",
                type=int,
                choices=list(range(11)),
                default=3,
                help="Per-shard C++ host restart budget per minute. Zero disables recovery.",
            )
            add(
                "--durability",
                choices=["periodic", "wal", "sync"],
                default="periodic",
                help="With --store, save periodically or commit before delivery with SQLite NORMAL (wal) or FULL (sync)",
            )
        if name == "loadtest":
            add(
                "--failover-round",
                type=int,
                default=0,
                help="Exit the disposable coordinator during round N. Requires --mirror.",
            )
            add(
                "--failover-stage",
                choices=["before", "between", "after"],
                help="Exit before saving, after writing only the first WAL file, or after both commits (default).",
            )
            add(
                "--parallel-shards",
                action="store_true",
                help="Use one synchronized load process per world for 2..8 shards",
            )
            add(
                "--fault-round",
                type=int,
                default=0,
                help="Recreate the disposable first host before publishing input round N. Zero disables the test.",
            )
            add(
                "--signal",
                nargs=3,
                metavar=("KEY", "STATE", "JSON"),
                help="One sender per shard changes a state value observed by that shard",
            )
            add(
                "--reconnect",
                action="store_true",
                help="Save individual test profiles and validate them after a full server restart. Requires --store.",
            )
            add(
                "--clients",
                type=int,
                default=8,
                help="Local clients in total (2..2048, up to 512 per shard)",
            )
            add("--rounds", type=int, default=100)
            add(
                "--turn-every",
                type=int,
                default=0,
                help="Reverse movement every N rounds on finite levels (0 for straight travel)",
            )
        if name == "join":
            add("url")
            add(
                "--profile",
                help="Private resume key path for trusted servers. Keep out of version control.",
            )
            add("--shard", type=int, default=0)
            add("--ops", default="[]")
            continue
        if name == "server":
            add("session")
            add(
                "--switch",
                action="store_true",
                help="Promote the local standby coordinator with live sockets",
            )
            add(
                "--checkpoint",
                action="store_true",
                help="Commit pending changes in a running persistent server and report durable frame numbers",
            )
            add("--stop", action="store_true")
            continue
        if name == "browser":
            add("--device", choices=["desktop", "phone", "tablet", "landscape"], default="desktop")
            add("--engine", choices=["chrome", "edge", "chromium", "webkit"], default="chrome")
            add("--out", required=True)
            add("--ops", default="[]")
            add("--play", action="store_true")
            add("--intro", action="store_true")
            add(
                "--peers", type=int, default=0, help="Start a private room with 2 to 4 real browser players"
            )
        if name in ("serve", "loadtest"):
            add(
                "--nodes",
                help="Private JSON file containing an array of {url,key} simulation worker entries",
            )
            add(
                "--roaming",
                action="store_true",
                help="Keep persistent profile ids and ownership across worlds. Requires a new or roaming store.",
            )
            if name == "loadtest":
                add("project", help="Verified web export")
                continue
            add("--portals", help="JSON array of spatial triggers. Requires --roaming.")
            add("--bind", default="127.0.0.1")
            add("--port", type=int, default=0)
            add("--players", type=int, default=0)

        add("project", help="Project directory" if name != "verify" else "Build directory")
        if name in ("android", "ios"):
            add("--out", required=True)
            add("--bundle", default="dev.haeon.game")
            add("--ops", help="Embed a deterministic startup replay and write an app-local report")
            if name == "android":
                add("--sdk")
                add("--ndk")
                add("--tools")
                add("--jar")
                add("--abi", choices=["arm64-v8a", "x86_64", "both"], default="arm64-v8a")
                signing = q.add_mutually_exclusive_group()
                signing.add_argument("--unsigned", action="store_true")
                signing.add_argument(
                    "--keystore", help="Release keystore, password via HAEON_KEYSTORE_PASSWORD"
                )
                add("--key-alias", help="Signing key alias")
                add("--version-code", type=int, default=15)
                add("--version-name", default=VERSION)
                add(
                    "--emulator",
                    help="Install a fresh QA package only on this emulator serial and verify startup replay",
                )
                add(
                    "--expect-zone",
                    type=int,
                    help="Wait for a specified roaming world index during a connected emulator test",
                )
                add("--adb", help="Android platform-tools adb path")
                add("--adb-port", type=int, default=5037)
                add("--report", help="Write a new JSON report for an emulator run")
                add("--capture", help="Write a new emulator PNG screenshot")
            else:
                add("--mode", choices=["project", "simulator", "device", "archive"], default="project")
                add("--team")
        if name == "init":
            add(
                "--template",
                choices=[
                    "blank",
                    "vesper",
                    "foundry",
                    "glade",
                    "harbor",
                    "pulse",
                    "marea",
                    "horizon",
                    "highlands",
                    "atrium",
                    "studio",
                    "stride",
                    "atelier",
                ],
                default="blank",
            )
            add("--title")
            add("--side", type=int, default=32)
            add("--seed", type=int, default=732)
            add("--density", type=int, default=3600)
        if name == "get":
            add("pointer", nargs="?", default="")
            add("--compiled", action="store_true")
        if name == "patch":
            add("changes")
        if name == "blender":
            add("--collection", default="")
            add("--exe")
            add("id", nargs="?")
            add("file", nargs="?")
        if name == "asset":
            add("id")
            add("file")
        if name == "surface":
            from surfaces import PRESETS

            add("id")
            add("--preset", choices=PRESETS, required=True)
            add("--resolution", type=int, choices=[64, 128, 256, 512, 1024], default=256)
            add("--seed", type=int, default=17)
            add("--scale", type=float, default=1.0)
            add("--replace", action="store_true")
        if name in ("asset", "blender", "surface", "patch", "undo"):
            add("--rev", help="Expected revision from validate")
            if name not in ("asset", "blender", "surface"):
                add("--dry-run", action="store_true")
            else:
                q.set_defaults(dry_run=False)
        if name == "trace":
            add("--panorama", action="store_true")
            add("--raw", action="store_true")
            add("--samples", type=int, default=16)
            add("--bounces", type=int, default=4)
            add("--aperture", type=float, default=0)
            add("--focus", type=float, default=5)
            add("--seed", type=int, default=42)
        if name == "record":
            add("--fps", type=int, choices=[15, 20, 30, 60], default=30)
        if name in ("capture", "trace", "build", "record", "web", "html"):
            add("--out", required=True)
        if name in (
            "run",
            "live",
            "benchmark",
            "capture",
            "trace",
            "record",
            "simulate",
            "build",
            "web",
            "html",
        ):
            add("--quality", choices=["low", "medium", "high"], default="medium")
        if name in ("run", "live", "benchmark", "capture", "trace", "record", "simulate"):
            add("--size", default="1280x720", help="Window size in pixels")
            add("--driver", choices=["auto", "hardware", "warp"], default="auto")
            add("--mute", action="store_true", help="Mute interactive audio")
            add("--no-hud", action="store_true")
        if name in ("live", "send", "run", "benchmark", "capture", "trace", "record", "simulate"):
            add("--load", help="Load snapshot JSON")
            add("--timeout", type=float, default=120)
        if name == "live":
            add("--headless", action="store_true")
            add("--resume", action="store_true")
        if name == "send":
            add("session")
        if name in ("android", "ios", "run"):
            add("--connect", help="Native multiplayer server origin, such as http://127.0.0.1:8080")
            add("--shard", type=int, default=0)
        if name == "run":
            add(
                "--updates",
                type=int,
                default=0,
                help="Headless Windows network test with a fixed acknowledgment count",
            )
            add("--profile", help="Private resume key file for a trusted server with --store")
            add("--wait", action="store_true")
        if name in ("benchmark", "capture", "trace", "record", "simulate", "send"):
            add("--ops", default="[]", help="Operation array, @file or - for stdin")
            add("--save", help="Write final snapshot JSON")
        if name == "capture":
            add("--warmup", type=int, default=0, help="Additional draws before the captured frame")
        if name == "benchmark":
            add("--frames", type=int, default=120)
    return p, table


def catalog():
    return {
        k: {
            "help": HELP[k],
            **(
                {
                    "exactlyOne": ["profile", "player", "party", "list"],
                    "requires": {
                        "party": ["to", "from_shard"],
                        "to": ["from_shard"],
                        "at": ["to"],
                        "request": ["to"],
                    },
                }
                if k == "travel"
                else {}
            ),
            "arguments": [
                {
                    "name": a.dest,
                    "flags": a.option_strings,
                    "nargs": a.nargs if a.nargs is not None else 1,
                    "required": a.required,
                    "default": a.default,
                    "choices": list(a.choices) if a.choices is not None else None,
                    "help": a.help,
                }
                for a in q._actions
                if a.dest != "help"
            ],
        }
        for k, q in table.items()
    }


def call(argv, stream=False):
    try:
        require(
            isinstance(argv, list) and all(isinstance(s, str) for s in argv),
            "argv must be an array of strings",
        )
        if stream:
            require(
                argv and argv[0] != "rpc" and not set(argv) & {"--help", "-h", "-"},
                "RPC accepts inline JSON or @file, no stdin or nested RPC",
            )
        a = top.parse_args(argv)
        if stream and a.cmd in ("narae", "appstore") and a.action == "login":
            raise Invalid("Use an interactive terminal to sign in")
        if stream and a.cmd == "appstore" and a.pack_login:
            require(
                os.getenv("AIEDUE_ADMIN_ID") and os.getenv("AIEDUE_ADMIN_PASSWORD"),
                "RPC cannot prompt for store credentials",
            )
        return {"ok": True, **dispatch(a)}
    except Exception as e:
        return dict(ok=False, error=type(e).__name__, message=str(e))


if __name__ == "__main__":
    for f in [sys.stdin, sys.stdout, sys.stderr]:
        if f:
            f.reconfigure(encoding="utf-8")
    top, table = parser()
    if sys.argv[1:] == ["rpc"]:
        for line in sys.stdin:
            token = None
            try:
                request = decode(line)
                token = request.get("id")
                res = call(request["argv"], True)
            except Exception as err:
                res = dict(ok=False, error=type(err).__name__, message=str(err))
            print(dump({"id": token, **res}), flush=True)
    else:
        res = call(sys.argv[1:])
        print(dump(res))
        sys.exit(0 if res.get("ok") else 2)
