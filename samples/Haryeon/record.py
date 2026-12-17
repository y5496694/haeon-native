"""Offline fixed-step renderer for Haeon Native. No screen capture or live clock dependency."""

import base64
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright


def record(html, score, destination, fps=60, width=1920, forces=None):
    assert fps in (30, 60)
    total = int(fps * 17.5)
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--enable-unsafe-swiftshader", "--disable-background-networking"],
        )
        page = b.new_page(viewport={"width": width, "height": width * 9 // 16})
        errors = []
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
              const jpg=c.toDataURL("image/jpeg",.973).split(",")[1];
              if(info.tick!==Math.round(t*60)||f.error()||!jpg)throw Error("Engine draw error at "+t);
              return jpg;
            }
        }""",
            [width, forces],
        )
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
                str(destination),
            ],
            stdin=subprocess.PIPE,
        )
        try:
            for i in range(total):
                data = base64.b64decode(page.evaluate("t=>grab(t)", i / fps))
                enc.stdin.write(data)

        finally:
            enc.stdin.close()
            rc = enc.wait()
            b.close()
        assert rc == 0 and not errors, (rc, errors)
        return dict(
            file=str(destination),
            frames=total,
            fps=fps,
            seconds=17.5,
            bytes=Path(destination).stat().st_size,
        )


if __name__ == "__main__":
    import sys

    print(record(*sys.argv[1:4]))
