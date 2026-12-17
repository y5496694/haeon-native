"""Bundle the Moonroad platformer, or run a deterministic replay on Haeon WASM."""

import base64
import json
import shutil
import subprocess
from pathlib import Path

from spec import require

ENGINE = Path(__file__).resolve().parents[1]
GAME = ENGINE / "samples/Moonroad"
WEB = ENGINE / "bin/web"
BUTTONS = {"left", "right", "jump", "attack", "dash"}


def read(path):
    return path.read_text(encoding="utf8")


def build(dest):
    require(dest.suffix.lower() == ".html", "Use --out game.html")
    scripts = [read(ENGINE / "web/core.js").replace("export ", "")]
    for name in ("road", "scenery", "sprites", "gallery", "music", "play"):
        scripts.append(read(GAME / (name + ".js")))
    page = read(GAME / "index.html").replace("@@RUNTIME@@", read(WEB / "haeon.js"))
    page = page.replace("@@GAME@@", "\n".join(scripts))
    page = page.replace(
        "@@WASM@@", base64.b64encode((WEB / "haeon.wasm").read_bytes()).decode()
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page, encoding="utf8", newline="\n")
    return {
        "file": str(dest),
        "bytes": dest.stat().st_size,
        "engine": "Haeon WebAssembly",
        "stages": 3,
    }


def command(a):
    require(
        (WEB / "haeon.wasm").is_file() and (WEB / "haeon.js").is_file(),
        "Run haeon rebuild-web",
    )
    if a.action == "build":
        require(a.out, "Specify --out")
        return build(Path(a.out).resolve())
    require(shutil.which("node"), "Install Node to play back inputs")
    raw = read(Path(a.ops[1:])) if a.ops.startswith("@") else a.ops
    try:
        steps = json.loads(raw)
    except ValueError:
        require(False, "Use a JSON array or @file.json")
    require(
        isinstance(steps, list) and len(steps) <= 10000, "Expected up to 10000 controls"
    )
    for step in steps:
        require(
            isinstance(step, dict) and set(step) <= BUTTONS | {"frames"},
            "Unknown input",
        )
        frames = step.get("frames", 1)
        require(type(frames) is int and 1 <= frames <= 36000, "Use 1..36000 frames")
        require(
            all(type(step.get(k, False)) is bool for k in BUTTONS),
            "Use boolean buttons",
        )
    require(sum(s.get("frames", 1) for s in steps) <= 216000, "Maximum 216000 frames")
    proc = subprocess.run(
        ["node", str(GAME / "replay.cjs")],
        check=False,
        input=json.dumps({"index": a.stage - 1, "ops": steps}),
        capture_output=True,
        text=True,
        encoding="utf8",
        timeout=60,
    )
    require(proc.returncode == 0, proc.stderr)
    result = json.loads(proc.stdout)
    if a.out:
        out = Path(a.out).resolve()
        require(out.suffix.lower() == ".json", "Use --out run.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2), encoding="utf8")
    return result
