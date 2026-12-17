"""Build the portable Haryeon field game. No remote dependencies at runtime."""

import base64
import gzip
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

from spec import require

ENGINE = Path(__file__).resolve().parents[1]
FIELD = ENGINE / "samples" / "Bloom"
ACTOR = ENGINE / "samples" / "Haryeon"


def bake():
    spec = importlib.util.spec_from_file_location(
        "bloom_clip", FIELD / "choreography.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.bake(FIELD / "field.glb")


def source(path):
    return path.read_text(encoding="utf8")


def build(dest):
    require(dest.suffix.lower() == ".html", "Use --out game.html")
    runtime = ENGINE / "bin/web"
    require((runtime / "haeon.wasm").is_file(), "Run haeon rebuild-web first")
    project = json.loads(source(ACTOR / "project.json"))
    project["title"] = "하련 · 꽃비의 정원"
    project["world"].update(gravity=0)
    project["entities"]["Haryeon"]["clip"] = "Ready"
    for key in ("sequences", "rules", "state"):
        project[key] = {}

    def pack(data):
        return base64.b64encode(gzip.compress(data, compresslevel=6, mtime=0)).decode()

    scripts = [
        source(ENGINE / "web/core.js").replace("export ", ""),
        source(ACTOR / "actor.js"),
        *(
            source(FIELD / name)
            for name in ("garden.js", "island.js", "vow.js", "play.js")
        ),
    ]
    text = source(FIELD / "index.html")
    sections = {
        "GAME": json.dumps(project, ensure_ascii=False),
        "FIELD": pack(bake()),
        "WASM": pack((runtime / "haeon.wasm").read_bytes()),
        "HAEON": source(runtime / "haeon.js"),
        "SCRIPTS": "\n".join(scripts),
    }
    for tag, value in sections.items():
        text = text.replace("@@" + tag + "@@", value)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf8")
    return {
        "file": str(dest),
        "bytes": dest.stat().st_size,
        "engine": "Haeon WebAssembly",
        "waves": 3,
        "enemies": 10,
    }


def command(a):
    if a.action == "build":
        require(a.out, "Specify --out")
        return build(Path(a.out).resolve())
    require(shutil.which("node"), "Install Node for combat simulation")
    raw = source(Path(a.ops[1:])) if a.ops.startswith("@") else a.ops
    try:
        steps = json.loads(raw)
    except ValueError:
        require(False, "Use a JSON array or @file.json")
    require(
        isinstance(steps, list) and len(steps) <= 10000,
        "Expected a list of up to 10000 controls",
    )
    for step in steps:
        require(
            isinstance(step, dict)
            and set(step) <= {"frames", "dx", "dz", "attack", "skill", "dash", "ult"},
            "Unknown input",
        )
        require(
            type(step.get("frames", 1)) is int and 1 <= step.get("frames", 1) <= 36000,
            "Use 1..36000 frames",
        )
        for key in ("dx", "dz"):
            require(
                type(step.get(key, 0)) in (int, float) and -1 <= step.get(key, 0) <= 1,
                "Expected -1..1 axis",
            )
        for key in ("attack", "skill", "dash", "ult"):
            require(type(step.get(key, False)) is bool, "Expected a boolean button")
    require(
        sum(step.get("frames", 1) for step in steps) <= 216000, "Maximum 216000 frames"
    )
    proc = subprocess.run(
        ["node", str(FIELD / "simulate.cjs")],
        check=False,
        input=raw,
        capture_output=True,
        text=True,
        encoding="utf8",
        timeout=30,
    )
    require(proc.returncode == 0, proc.stderr)
    state = json.loads(proc.stdout)
    if a.out:
        f = Path(a.out).resolve()
        require(f.suffix.lower() == ".json", "Use --out run.json")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(state, indent=2), encoding="utf8")
    return state
