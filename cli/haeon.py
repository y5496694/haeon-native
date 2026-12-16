"""Haeon • JSON-first project compiler, player and agent control surface."""

import argparse
import contextlib
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from spec import (
    VERSION,
    Invalid,
    require,
    schema,
    check,
    compile_project,
    file_hash,
    inspect_asset,
    FORMATS,
)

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
        write(tmp / "game/game.json", {**game, "quality": quality})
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
    if a.cmd == "capture":
        ops.append({"op": "capture", "path": a.out})
    elif a.cmd == "benchmark":
        check(a.frames, "ticks")
        ops.append({"op": "benchmark", "frames": a.frames})
    if a.load and a.cmd == "send":
        s = read(a.load)
        check_save(s, game)
        ops.insert(0, {"op": "restore", "snapshot": s})
    for op in ops:
        if op["op"] == "capture":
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
    while not path.exists():
        if proc and proc.poll() is not None and not path.exists():
            raise Invalid("Runtime exited " + str(proc.returncode))
        if time.monotonic() > end:
            raise Invalid("Timeout waiting for " + path.name)
        time.sleep(0.03)
    return read(path)


def run(a, root, game):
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
    head = (not play) or (live and a.headless)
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


def dispatch(a):
    cmd = a.cmd
    if cmd == "rebuild":
        os.environ.setdefault("VSLANG", "1033")
        build = Path(a.build_dir).resolve() if a.build_dir else HOME / "build"
        cmds = [
            ["cmake", "-S", str(HOME), "-B", str(build), "-DHAEON_PLAYER=ON", "-DCMAKE_BUILD_TYPE=Release"],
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
            executable=str(EXE), bytes=EXE.stat().st_size, sha256=file_hash(EXE), tests=p.stdout[-1200:]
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
    if cmd == "doctor":
        files = {f.name: f.stat().st_size if f.is_file() else 0 for f in [EXE]}
        return dict(
            ok=sys.version_info >= (3, 11) and os.name == "nt" and all(files.values()),
            version=VERSION,
            python=sys.version.split()[0],
            home=str(HOME),
            files=files,
        )
    if cmd == "schema":
        s = schema()
        if a.topic == "ops":
            s["$ref"] = "#/$defs/ops"
        if a.topic == "cli":
            return dict(commands=catalog(), version=VERSION)
        return s
    if cmd == "verify":
        root = Path(a.project).resolve()
        report = read(root / "manifest.json")
        require({"Haeon.exe", "game/game.json"}.issubset(report["sha256"]), "Not a Haeon game manifest")
        for name, expected in report["sha256"].items():
            p = (root / name).resolve()
            require(
                p.is_relative_to(root) and p.is_file() and file_hash(p) == expected,
                "Missing or modified " + name,
            )
        return dict(files=len(report["sha256"]), revision=report["revision"])
    root = Path(a.project).resolve()
    file = root / "project.json"
    if cmd == "init":
        require(
            not root.exists() or (root.is_dir() and not any(root.iterdir())),
            "New project requires an empty directory",
        )
        root.mkdir(parents=True, exist_ok=True)
        if a.template in ("vesper", "foundry"):
            example = HOME / "examples" / a.template.capitalize()
            raw = read(example / "project.json")
            if (example / "assets").exists():
                shutil.copytree(example / "assets", root / "assets")
            shutil.copyfile(example / "route.json", root / "route.json")
        else:
            raw = blank(a.title or root.name)
        if a.title:
            raw["title"] = a.title
        game, refs = compile_project(root, raw)
        write(file, raw)
        return info(game, refs)
    require(file.is_file(), "Missing " + str(file))
    if cmd in ("patch", "asset", "undo"):
        with lock(root):
            raw = read(file)
            history = root / ".haeon/history"
            if a.rev:
                prev, _ = compile_project(root, raw)
                require(prev["revision"] == a.rev, "Revision conflict")
            if cmd == "patch":
                updated = patch(raw, data(a.changes))
            elif cmd == "undo":
                backups = sorted(history.glob("*.json"))
                require(backups, "No more history")
                updated = read(backups[-1])
            else:
                check(a.id, "id")
                src = Path(a.file).resolve()
                ext = src.suffix.lower()
                require(any(ext in v for v in FORMATS.values()), "Unsupported asset")
                record = inspect_asset(src)
                updated = copy.deepcopy(raw)
                dest = root / "assets" / (record["sha256"] + ext)
                require(dest.resolve().is_relative_to(root), "Asset directory outside project")
                dest.parent.mkdir(exist_ok=True)
                if not dest.exists():
                    shutil.copyfile(src, dest)
                require(file_hash(dest) == record["sha256"], "Asset content mismatch")
                updated.setdefault("assets", {})[a.id] = dest.relative_to(root).as_posix()
            game, refs = compile_project(root, updated)
            changed = updated != raw
            if not a.dry_run and (changed or cmd == "undo"):
                if cmd != "undo":
                    write(history / (str(time.time_ns()) + ".json"), raw)
                write(file, updated)
                if cmd == "undo":
                    backups[-1].unlink()
            return dict(**info(game, refs), changed=changed, committed=not a.dry_run and changed)
    if cmd == "send":
        a.ops = data(a.ops)
        # A broken on-disk edit should not strand a preview.
        if not a.load and a.ops == [{"op": "quit"}]:
            return run(a, root, {})
    raw = read(file)
    if cmd == "get" and not a.compiled:
        return dict(value=find(raw, a.pointer))
    game, refs = compile_project(root, raw)
    if cmd == "validate":
        return info(game, refs)
    if cmd == "get":
        return dict(value=find(game, a.pointer))
    require(EXE.is_file(), "Native player missing. Run haeon rebuild first.")
    if cmd == "build":
        return package(root, game, Path(a.out).resolve(), a.quality, refs)
    return run(a, root, game)


HELP = {
    "rebuild": "Build the native player, shaders and tests with CMake.",
    "test": "Run end-to-end tests against the built native player.",
    "doctor": "Check the bundled Windows runtime and Python.",
    "schema": "Describe CLI, authoring or automation inputs.",
    "rpc": "Process JSON Lines, one {id, argv} per line.",
    "init": "Create a project in an empty directory.",
    "get": "Read the project or a JSON Pointer.",
    "validate": "Compile and validate without launching.",
    "patch": "Apply atomic JSON Patch. Pass a JSON array, @file or - for stdin.",
    "undo": "Restore the previous committed project.",
    "asset": "Import GLB, PCM16 WAV, PNG or JPEG by content hash.",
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
        if name == "schema":
            add("topic", choices=["project", "ops", "cli"], nargs="?", default="project")
        if name == "rebuild":
            add("--build-dir", help="CMake binary directory")
        if name in ("doctor", "schema", "rpc", "rebuild", "test"):
            continue
        add("project", help="Project directory" if name != "verify" else "Build directory")
        if name == "init":
            add("--template", choices=["blank", "vesper", "foundry"], default="blank")
            add("--title")
        if name == "get":
            add("pointer", nargs="?", default="")
            add("--compiled", action="store_true")
        if name == "patch":
            add("changes")
        if name == "asset":
            add("id")
            add("file")
        if name in ("asset", "patch", "undo"):
            add("--rev", help="Expected revision from validate")
            if name != "asset":
                add("--dry-run", action="store_true")
            else:
                q.set_defaults(dry_run=False)
        if name == "record":
            add("--fps", type=int, choices=[15, 20, 30, 60], default=30)
        if name in ("capture", "build", "record"):
            add("--out", required=True)
        if name in ("run", "live", "benchmark", "capture", "record", "simulate", "build"):
            add("--quality", choices=["low", "medium", "high"], default="medium")
        if name in ("run", "live", "benchmark", "capture", "record", "simulate"):
            add("--size", default="1280x720", help="Window size in pixels")
            add("--driver", choices=["auto", "hardware", "warp"], default="auto")
            add("--mute", action="store_true", help="Mute interactive audio")
            add("--no-hud", action="store_true")
        if name in ("live", "send", "run", "benchmark", "capture", "record", "simulate"):
            add("--load", help="Load snapshot JSON")
            add("--timeout", type=float, default=120)
        if name == "live":
            add("--headless", action="store_true")
            add("--resume", action="store_true")
        if name == "send":
            add("session")
        if name == "run":
            add("--wait", action="store_true")
        if name in ("benchmark", "capture", "record", "simulate", "send"):
            add("--ops", default="[]", help="Operation array, @file or - for stdin")
            add("--save", help="Write final snapshot JSON")
        if name == "benchmark":
            add("--frames", type=int, default=120)
    return p, table


def catalog():
    return {
        k: {
            "help": HELP[k],
            "arguments": [
                {
                    "name": a.dest,
                    "flags": a.option_strings,
                    "required": a.required,
                    "default": a.default,
                    "choices": a.choices,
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
