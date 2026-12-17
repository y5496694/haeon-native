"""Offline fixed-step renderer for Haeon Native. No screen capture or live clock dependency."""

import base64
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


def record(html, score, destination, fps=60, width=1920, forces=None):
    assert fps in (30, 60)
    total = int(fps * 17.5)
    destination = Path(destination).resolve()
    with (
        sync_playwright() as pw,
        TemporaryDirectory(prefix="haeon-", dir=destination.parent) as tmp,
    ):
        target = Path(tmp) / "render.mp4"
        errors = []
        restarts = 0
        browser = None

        def start(software=False):
            nonlocal browser
            browser = pw.chromium.launch(
                channel="chrome",
                headless=True,
                args=["--enable-unsafe-swiftshader", "--disable-background-networking"]
                + (["--use-angle=swiftshader"] if software else []),
            )
            page = browser.new_page(
                viewport={"width": width, "height": width * 9 // 16}
            )
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(Path(html).resolve().as_uri())
            page.wait_for_function("!!window.haeonSummon||window.fail", timeout=45000)
            page.evaluate(
                """([size,forces])=>{
                const f=window.haeonSummon,c=f.canvas;
                if(f.offline)f.offline();
                if(forces)f.wind(forces);
                c.width=size;c.height=size*9/16;
                window.grab=t=>{
                  let info=f.render(t);
                  // Some drivers return a black composite one tick before the
                  // WebGL loss event. The first frame intentionally fades from black.
                  if(t>=5&&t<12.25){
                    const ctx=c.getContext('2d');
                    let light=0;
                    for(const x of [.25,.5,.75]){
                      const pixel=ctx.getImageData(Math.floor(x*c.width),c.height>>1,1,1).data;
                      light+=pixel[0]+pixel[1]+pixel[2];
                    }
                    if(!light)throw Error('Lost renderer at '+t);
                  }
                  const jpg=c.toDataURL("image/jpeg",.973).split(",")[1];
                  const err=f.error();
                  if(err===0x9242)throw Error('Lost renderer at '+t);
                  if(err||info.tick!==Math.round(t*60)||!jpg)throw Error("Engine draw error at "+t);
                  return jpg;
                }
            }""",
                [width, forces],
            )
            return page

        page = start()
        enc = subprocess.Popen(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "image2pipe",
                "-c:v",
                "mjpeg",
                "-framerate",
                str(fps),
                "-i",
                "-",
                "-i",
                str(score),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-threads",
                "6",
                "-preset",
                "fast",
                "-vf",
                "scale=in_range=full:out_range=limited:out_color_matrix=bt709,format=yuv420p",
                "-colorspace",
                "bt709",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                "-c:a",
                "aac",
                "-b:a",
                "256k",
                "-ar",
                "48000",
                "-movflags",
                "+faststart",
                "-t",
                "17.5",
                str(target),
            ],
            stdin=subprocess.PIPE,
        )
        try:
            using_software = False
            for i in range(total):
                while True:
                    try:
                        data = base64.b64decode(page.evaluate("t=>grab(t)", i / fps))
                        break
                    except PlaywrightError as err:
                        # The simulation can seek to any fixed tick from the same
                        # initial wind. Never write a failed or duplicated frame.
                        transient = any(
                            token in str(err).lower()
                            for token in (
                                "lost renderer",
                                "page crashed",
                                "target crashed",
                                "browser has been closed",
                            )
                        )
                        if not transient or restarts >= 2:
                            raise
                        restarts += 1
                        browser.close()
                        # A driver can fail on the exact same draw after restart.
                        # Retry that tick on ANGLE's CPU backend at full resolution.
                        using_software = True
                        page = start(software=True)
                enc.stdin.write(data)
                if using_software and i + 1 < total:
                    browser.close()
                    page = start()
                    using_software = False

        finally:
            try:
                enc.stdin.close()
            finally:
                rc = enc.wait()
                browser.close()
        if rc != 0 or errors:
            raise RuntimeError((rc, errors))
        target.replace(destination)
        return dict(
            file=str(destination),
            frames=total,
            fps=fps,
            restarts=restarts,
            seconds=17.5,
            bytes=Path(destination).stat().st_size,
        )


if __name__ == "__main__":
    import sys

    print(record(*sys.argv[1:4]))
