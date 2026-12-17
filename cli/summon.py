"""Offline commands for the Haryeon sample and its Haeon WebAssembly cinematic."""

import base64
import importlib.util
import math
import shutil
import sys
import tempfile
from pathlib import Path

from spec import Invalid, require

ENGINE = Path(__file__).resolve().parents[1]
ROOT = ENGINE / "samples" / "Haryeon"


def module(name):
    spec = importlib.util.spec_from_file_location(
        "summon_" + name, ROOT / (name + ".py")
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def orbit_camera(a):
    custom = a.elevation is not None or a.distance is not None
    require(
        not custom or a.action == "capture",
        "Use --elevation and --distance with capture",
    )
    if a.elevation is not None:
        require(-90 < a.elevation < 90, "Elevation must be between -90 and 90 degrees")
    if a.distance is not None:
        require(
            math.isfinite(a.distance) and a.distance > 0,
            "Use a positive finite camera distance",
        )
    if a.action != "capture" or not (
        a.model or a.face or a.hand or a.angle != 0 or custom
    ):
        return None
    require(math.isfinite(a.angle), "Invalid azimuth")
    return {
        "a": math.radians(a.angle),
        "b": 0.04 if a.elevation is None else math.radians(a.elevation),
        "d": a.distance
        if a.distance is not None
        else 1.03
        if a.face
        else 0.57
        if a.hand
        else 3.58,
        "y": 1.55 if a.face else 1.04,
        "focus": "face" if a.face else a.hand,
    }


def command(a):
    require(a.out, "Specify --out")
    camera = orbit_camera(a)
    require(not (a.face and a.hand), "Select either --face or --hand")
    require(
        a.action == "capture" or (a.advance is None and a.gust is None),
        "Use --gust or --advance with capture",
    )
    require(
        a.action != "build" or (a.wind is None and not a.no_physics),
        "Use --wind or --no-physics with render or capture",
    )
    require(
        not a.no_physics or (not a.wind and not a.gust and not a.advance),
        "Wind requires physics",
    )
    require(a.advance is None or 0 <= a.advance <= 600, "Expected 0..600 steps")
    require(not a.gust or a.advance != 0, "Use a positive --advance with --gust")
    require(
        all(math.isfinite(n) for v in (a.gust, a.wind) if v for n in v),
        "Use finite wind components",
    )
    forces = {"enabled": not a.no_physics, "wind": a.wind or [1, 0, 0]}
    settle = {"advance": a.advance if a.advance is not None else 12 if a.gust else 0}
    if a.gust:
        settle["gust"] = a.gust
    dest = Path(a.out).resolve()
    suffixes = {"build": (".html",), "capture": (".jpg", ".jpeg"), "render": (".mp4",)}
    require(
        dest.suffix.lower() in suffixes[a.action], "Expected " + suffixes[a.action][0]
    )
    require((ENGINE / "bin/web/haeon.wasm").exists(), "Run haeon rebuild-web first")
    if a.action == "build":
        return module("bundle").build(dest)
    deps = ENGINE / ".haeon" / "flight-deps"
    if deps.is_dir() and str(deps) not in sys.path:
        sys.path.append(str(deps))
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise Invalid(
            "Install Playwright and Chrome for capture and rendering"
        ) from None
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        page = Path(d) / "player.html"
        module("bundle").build(page)
        if a.action == "render":
            require(shutil.which("ffmpeg"), "Install ffmpeg for video")
            return module("record").record(
                page, ROOT / "assets/score.mp3", dest, a.fps, a.width, forces
            )
        require(
            0 <= a.time <= 17.5 and math.isfinite(a.angle), "Invalid frame or angle"
        )
        with sync_playwright() as pw:
            for software in (False, True):
                browser = pw.chromium.launch(
                    channel="chrome",
                    args=[
                        "--enable-unsafe-swiftshader",
                        "--disable-background-networking",
                    ]
                    + (["--use-angle=swiftshader"] if software else []),
                )
                try:
                    tab = browser.new_page()
                    tab.goto(page.as_uri())
                    tab.wait_for_function(
                        "!!window.haeonSummon?.offline", timeout=45000
                    )
                    data = tab.evaluate(
                        """([t,width,camera,forces,settle])=>{
                        const h=haeonSummon;
                        h.offline();
                        h.canvas.width=width;h.canvas.height=width*9/16;
                        h.wind(forces);
                        h.scene(t);
                        const stats=h.wind(settle);
                        let info=h.render(t,camera?'inspect':'film',camera);
                        const jpg=h.canvas.toDataURL('image/jpeg',.973).split(',')[1];
                        const error=h.error();
                        if(error===0x9242)return null;
                        if(error||!jpg||info.tick!==Math.round(t*60))throw Error("WebGL draw error");
                        if(camera||(t>=5&&t<12.25)){
                            const ctx=h.canvas.getContext("2d");
                            const visible=[.25,.5,.75].some(x=>{
                                const pixel=ctx.getImageData(Math.floor(x*width),h.canvas.height>>1,1,1).data;
                                return pixel[0]+pixel[1]+pixel[2]>0;
                            });
                            if(!visible)return null;
                        }
                        return [{...info,physics:stats},jpg];
                    }""",
                        [
                            a.time,
                            a.width,
                            camera,
                            forces,
                            settle,
                        ],
                    )
                    if data is None:
                        require(not software, "No valid frame after WebGL recovery")
                        continue
                    dest.write_bytes(base64.b64decode(data[1]))
                    return dict(
                        file=str(dest),
                        bytes=dest.stat().st_size,
                        softwareRetry=software,
                        **data[0],
                    )
                finally:
                    browser.close()
