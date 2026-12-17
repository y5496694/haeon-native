"""Build, simulate, and photograph the same standalone flight."""

import importlib.util
import json
import shutil
import subprocess
import tempfile
import sys
from pathlib import Path

from spec import Invalid, require

ROOT = Path(__file__).resolve().parents[1] / "samples" / "Gwanghyewon"
CHANNELS = ("forward", "right", "climb", "turn", "tilt", "fast", "tour")


def route(start, ops):
    require(isinstance(ops, list) and len(ops) <= 512, "Invalid route")
    result = [dict(place=start, frames=0, controls=[0] * 7)]
    total = 0
    for op in ops:
        require(
            isinstance(op, dict) and set(op) <= set(CHANNELS) | {"place", "frames"},
            "Unknown flight control",
        )
        frames = op.get("frames", 1)
        place = op.get("place", 0)
        require(type(frames) is int and 0 <= frames <= 36000, "Invalid frames")
        require(type(place) is int and 0 <= place <= 9, "Invalid place")
        values = [op.get(k, 0) for k in CHANNELS]
        require(
            all(type(x) in (float, int) and -1 <= x <= 1 for x in values)
            and values[-1] in (0, 1)
            and values[-2] in (-1, 0, 1),
            "Invalid axis",
        )
        total += frames
        result.append(dict(place=place, frames=frames, controls=values))
    require(total <= 36000, "Maximum route is ten minutes")
    return result


def build(out):
    spec = importlib.util.spec_from_file_location("flight_bundle", ROOT / "bundle.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out.parent.mkdir(parents=True, exist_ok=True)
    return module.build(out)


def command(a, ops):
    if a.action == "simulate":
        require(
            not a.out and not a.dusk,
            "No output path or lighting needed for a simulation",
        )
        require(shutil.which("node"), "Install Node.js for flight simulation")
        result = subprocess.run(
            ["node", str(ROOT / "simulate.cjs")],
            input=json.dumps(route(a.place, ops)),
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        )
        return json.loads(result.stdout)
    require(a.out, "Specify --out")
    out = Path(a.out).resolve()
    if a.action == "build":
        require(
            out.suffix.lower() == ".html" and not ops and not a.dusk and a.place == 1,
            "Use build --out FILE.html",
        )
        return build(out)
    require(out.suffix.lower() in (".jpg", ".jpeg"), "Specify --out FILE.jpg")
    steps = route(a.place, ops)
    deps = ROOT.parents[1] / ".haeon" / "flight-deps"
    if deps.is_dir() and str(deps) not in sys.path:
        sys.path.append(str(deps))
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise Invalid("Capture needs Python playwright and Chrome") from None
    with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
        page = Path(d) / "flight.html"
        build(page)
        browser = pw.chromium.launch(
            channel="chrome",
            args=["--disable-background-networking", "--enable-unsafe-swiftshader"],
        )
        try:
            tab = browser.new_page(viewport=dict(width=1680, height=960))
            tab.goto(page.as_uri(), timeout=90000)
            tab.wait_for_function("!!window.haeonFlight", timeout=90000)
            state = tab.evaluate(
                """([steps,dusk])=>{
              let f=window.haeonFlight;
              if(dusk)f.sunlight();
              return f.replay(steps);
            }""",
                [steps, a.dusk],
            )
            out.parent.mkdir(parents=True, exist_ok=True)
            # Use the canvas action so the exported image contains no HUD.
            with tab.expect_download() as download:
                tab.keyboard.press("p")
            download.value.save_as(out)
            require(tab.evaluate("haeonFlight.error()") == 0, "WebGL error")
        finally:
            browser.close()
    return dict(file=str(out), bytes=out.stat().st_size, state=state)
