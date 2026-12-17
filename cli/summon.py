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


def command(a):
    require(a.out, "Specify --out")
    require(not (a.face and a.hand), "Select either --face or --hand")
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
                page, ROOT / "assets/score.mp3", dest, a.fps, a.width
            )
        require(
            0 <= a.time <= 17.5 and math.isfinite(a.angle), "Invalid frame or angle"
        )
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                channel="chrome",
                args=["--enable-unsafe-swiftshader", "--disable-background-networking"],
            )
            try:
                tab = browser.new_page()
                tab.goto(page.as_uri())
                tab.wait_for_function("!!window.haeonSummon?.offline", timeout=45000)
                data = tab.evaluate(
                    """([t,width,model,angle,face,hand])=>{
                    const h=haeonSummon;
                    h.offline();
                    h.canvas.width=width;h.canvas.height=width*9/16;
                    let info=h.render(t,model?'inspect':'film',{a:angle,b:.04,d:face?1.03:hand ? .57 : 3.58,y:face?1.55:1.04,focus:face?"face":hand});
                    if(h.error())throw Error("WebGL draw error");
                    return [info,h.canvas.toDataURL('image/jpeg',.973).split(',')[1]];
                }""",
                    [
                        a.time,
                        a.width,
                        bool(a.model or a.face or a.hand or a.angle != 0),
                        math.radians(a.angle),
                        a.face,
                        a.hand,
                    ],
                )
                dest.write_bytes(base64.b64decode(data[1]))
                return dict(file=str(dest), bytes=dest.stat().st_size, **data[0])
            finally:
                browser.close()
