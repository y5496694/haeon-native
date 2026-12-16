"""Build the shared runtime with Emscripten and export static web projects."""

import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from spec import VERSION, file_hash, require
from terrain import bake

HOME = Path(__file__).resolve().parents[1]
BIN = HOME / "bin/web"


def compile_web():
    compiler = os.environ.get("HAEON_EMXX") or shutil.which("em++")
    require(
        compiler and Path(compiler).is_file(), "Activate emsdk, or set HAEON_EMXX to the em++ executable"
    )
    sources = [
        f"src/{f}.cpp"
        for f in (
            "world",
            "geometry",
            "physics",
            "model",
            "stream",
            "virtual",
            "animation",
            "matching",
            "replica",
            "web",
        )
    ]
    BIN.mkdir(parents=True, exist_ok=True)
    flags = [
        "-std=c++20",
        "-O3",
        "-fexceptions",
        "-sALLOW_MEMORY_GROWTH",
        "-sMODULARIZE",
        "-sEXPORT_NAME=Haeon",
        "-sEXPORTED_FUNCTIONS=_malloc,_free,_hn",
        "-sEXPORTED_RUNTIME_METHODS=FS,UTF8ToString,HEAPU8",
        "-sSTACK_SIZE=2097152",
        "-sENVIRONMENT=web,node",
        "-sFILESYSTEM=1",
        "--no-entry",
    ]
    proc = subprocess.run(
        [compiler, *sources, *flags, "-o", "bin/web/haeon.js"],
        cwd=HOME,
        capture_output=True,
        encoding="utf8",
        errors="replace",
        timeout=600,
    )
    require(not proc.returncode, (proc.stdout + proc.stderr)[-3500:])
    return {"bytes": (BIN / "haeon.wasm").stat().st_size, "sha256": file_hash(BIN / "haeon.wasm")}


def export(root, game, dest, quality, refs, write):
    require(not dest.exists(), "Choose a new output directory")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=dest.parent))
    try:
        for name in ("haeon.wasm", "haeon.js"):
            require((BIN / name).is_file(), "Run rebuild-web first")
            shutil.copyfile(BIN / name, tmp / name)
        for file in (HOME / "web").iterdir():
            if file.is_file():
                shutil.copyfile(file, tmp / file.name)
        mesh_ranges = {}
        for key, rel in game["assets"].items():
            target = tmp / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / rel, target)
            require(file_hash(target) == refs[key]["sha256"], "Asset changed during export")
            if target.suffix.lower() == ".hvg":
                with target.open("rb") as mesh:
                    magic, length = struct.unpack("<4sI", mesh.read(8))
                require(
                    magic == b"HVG1" and 0 < length <= 32 * 1024**2 and length + 8 <= target.stat().st_size,
                    "Bad mesh index",
                )
                mesh_ranges[key] = dict(size=target.stat().st_size, header=8 + length)
        write(tmp / "room.json", {"players": 0})
        compiled = bake(game, tmp)
        write(tmp / "game.json", {**compiled, "quality": quality, "virtualFiles": mesh_ranges})
        files = {f.relative_to(tmp).as_posix(): file_hash(f) for f in tmp.rglob("*") if f.is_file()}
        write(
            tmp / "manifest.json",
            dict(version=VERSION, platform="web", revision=game["revision"], sha256=files),
        )
        tmp.rename(dest)
        return dict(path=str(dest), files=len(files), revision=game["revision"])
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)


def single_file(folder, dest):
    """Self-contained local single-player build. Lazy HTTP paging needs the directory build."""
    import base64
    import html
    import json

    require(not dest.exists() and dest.suffix.lower() == ".html", "Choose a new html output")
    require(not (folder / "pages").exists(), "Use web for disk-streamed worlds")

    def text(name):
        return (folder / name).read_text(encoding="utf8")

    require(
        sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) <= 96 * 1024**2,
        "Use directory web export for large games",
    )
    payload = {
        p.relative_to(folder).as_posix(): base64.b64encode(p.read_bytes()).decode()
        for p in folder.rglob("*")
        if p.is_file() and (p.suffix in (".wasm", ".json") or "assets" in p.relative_to(folder).parts)
    }
    script = "\n".join(line for line in text("player.js").splitlines() if not line.startswith("import "))
    script = (
        "window.localGame="
        + json.dumps(payload)
        + ";\n"
        + text("core.js")
        + "\n"
        + text("race.js")
        + "\n"
        + text("gl.js")
        + "\n"
        + script
    )
    page = text("index.html").replace(
        '<link rel="stylesheet" href="style.css">', "<style>" + text("style.css") + "</style>"
    )
    page = page.replace(
        '<script src="haeon.js"></script>',
        "<script>" + text("haeon.js").replace("</script", r"<\/script") + "</script>",
    )
    page = page.replace(
        '<script type="module" src="player.js"></script>',
        '<script type="module">' + script.replace("</script", r"<\/script") + "</script>",
    )
    notices = "\n".join(text(p.name) for p in folder.glob("*.txt"))
    page = page.replace("</html>", '<template id="licenses">' + html.escape(notices) + "</template></html>")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf8") as out:
        out.write(page)
    return dict(path=str(dest), bytes=dest.stat().st_size, sha256=file_hash(dest))
