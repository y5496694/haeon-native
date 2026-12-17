"""Exercise the interactive desktop controls in Chrome, with and without Pointer Lock."""

from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright
from bundle import build


def check(browser, fallback):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "flight.html"
        build(path)
        page = browser.new_page(viewport={"width": 1180, "height": 720})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        if fallback:
            page.add_init_script(
                "Element.prototype.requestPointerLock = () => Promise.reject(new Error('Unsupported'))"
            )
        page.goto(path.as_uri())
        page.wait_for_function("!!window.haeonFlight", timeout=90000)

        def state():
            return page.evaluate("haeonFlight.state()")

        page.mouse.click(520, 370)
        page.wait_for_function(
            "document.body.classList.contains('locked')", timeout=5000
        )
        assert page.evaluate(
            "document.pointerLockElement === document.getElementById('canvas')"
        ) == (not fallback)
        start = state()
        page.keyboard.down("w")
        page.mouse.move(622, 329, steps=4)
        page.wait_for_function("haeonFlight.state()[2]<99.7", timeout=10000)
        page.keyboard.up("w")
        current = state()
        assert current[6] > start[6] and current[7] > start[7]
        page.keyboard.press("Escape")
        page.wait_for_function(
            "!document.pointerLockElement && !document.body.classList.contains('locked')",
            timeout=5000,
        )
        yaw = state()[6]
        page.mouse.move(480, 327)
        assert abs(yaw - state()[6]) < 0.001
        page.keyboard.press("f")
        page.wait_for_function(
            "document.body.classList.contains('locked')", timeout=5000
        )
        page.mouse.move(562, 318)
        page.wait_for_function(
            "old => haeonFlight.state()[6] > old + .02", arg=yaw, timeout=5000
        )
        page.keyboard.press("f")
        page.wait_for_function(
            "!document.pointerLockElement && !document.body.classList.contains('locked')",
            timeout=5000,
        )
        assert page.evaluate("haeonFlight.error()") == 0 and not errors, errors
        page.close()
        print("PASS", "fallback" if fallback else "pointer lock", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome",
            args=["--disable-background-networking", "--enable-unsafe-swiftshader"],
        )
        try:
            for fallback in (False, True):
                check(browser, fallback)
        finally:
            browser.close()
