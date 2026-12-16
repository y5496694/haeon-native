"""Optional local WebGL replay and capture driver, with real touch events."""

from pathlib import Path

from spec import check, require


def replay(a, ops, server):
    from playwright.sync_api import sync_playwright

    check(ops, "ops")
    sizes = {"desktop": (1440, 900), "phone": (390, 844), "tablet": (1024, 768), "landscape": (844, 390)}
    width, height = sizes[a.device]
    out = Path(a.out).resolve()
    require(out.suffix.lower() == ".png", "Use PNG output")
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        settings = {
            "headless": True,
            "args": ["--disable-background-networking", "--no-first-run"] if a.engine != "webkit" else [],
        }
        if a.engine == "chrome":
            settings["channel"] = "chrome"
        if a.engine == "edge":
            settings["channel"] = "msedge"
        browser = (p.webkit if a.engine == "webkit" else p.chromium).launch(**settings)
        try:
            mobile = a.device != "desktop"
            page = browser.new_page(
                viewport=dict(width=width, height=height),
                is_mobile=mobile,
                has_touch=mobile,
                device_scale_factor=1,
                locale="ko-KR",
            )
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.on(
                "console",
                lambda m: errors.append(m.text) if m.type == "error" and "404" not in m.text else None,
            )
            page.goto(server["url"], timeout=60000)
            page.wait_for_function(
                "window.haeon || !document.querySelector('#error').hidden", timeout=60000
            )
            require(page.evaluate("!!window.haeon"), str(errors) + page.locator("#error").inner_text())
            results = []
            for op in ops:
                k = op["op"]
                if k == "assert":
                    state = page.evaluate('async()=> (await haeon.execute([{op:"state"}]))[0]')
                    for key, want in op["check"].items():
                        obj = state
                        for field in key.split("."):
                            obj = obj[int(field)] if type(obj) is list else obj[field]
                        if type(want) is dict:
                            require(abs(obj - want["near"]) <= want.get("tolerance", 0.01), key)
                        else:
                            require(obj == want, key + " failed")
                else:
                    require(
                        k not in ("capture", "trace", "quit", "reload", "benchmark"),
                        "Use --out and one browser session per capture",
                    )
                    results += page.evaluate("op=>haeon.execute([op])", op)
            if not a.play and not a.intro:
                page.evaluate("document.getElementById('intro').hidden=true")
            if a.peers:
                others = []
                for j in range(a.peers - 1):
                    other = browser.new_page(viewport={"width": 640, "height": 360})
                    other.on("pageerror", lambda err: errors.append(str(err)))
                    other.goto(server["url"], timeout=60000)
                    other.locator("#play:enabled").click(timeout=60000)
                    others.append(other)
            elif a.play and ops:
                state = page.evaluate('async()=> (await haeon.execute([{op:"state"}]))[0]')
                require(
                    not state["snapshot"]["won"], "Route already finished. Omit --play for ending capture."
                )
            before = page.evaluate("haeon.stats()")
            if a.play:
                if mobile:
                    page.locator("#play").tap()
                else:
                    page.locator("#play").click()
                page.wait_for_function("f=>haeon.stats().frame>f", arg=before["frame"], timeout=30000)
                if mobile and a.engine != "webkit":
                    session = page.context.new_cdp_session(page)
                    box = page.locator("#stick").bounding_box()
                    require(box, "Touch controls not visible")
                    x, y = box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5
                    frame = page.evaluate("haeon.stats().frame")
                    for typ, dy in [("touchStart", 0), ("touchMove", -42)]:
                        session.send(
                            "Input.dispatchTouchEvent",
                            dict(type=typ, touchPoints=[dict(x=x, y=y + dy, id=1)]),
                        )
                    page.wait_for_function("f=>haeon.stats().frame>f+12", arg=frame, timeout=30000)
                    session.send("Input.dispatchTouchEvent", dict(type="touchEnd", touchPoints=[]))
                    after = page.evaluate("haeon.stats()")
                    require(
                        sum((before["eye"][k] - after["eye"][k]) ** 2 for k in [0, 2]) > 0.01,
                        "No movement from touch",
                    )
            if a.peers:
                for client in [page, *others]:
                    client.wait_for_function(
                        "n=>haeon.stats().players===n && haeon.stats().frame>=120",
                        arg=a.peers,
                        timeout=60000,
                    )
                    require(not client.evaluate("haeon.stats().glError"), "Remote WebGL error")
            page.screenshot(path=str(out), timeout=60000)
            stats = page.evaluate("haeon.stats()")
            require(
                not stats["glError"] and stats["draws"] and not errors,
                "WebGL error " + str(stats["glError"]) + str(errors)[:1200],
            )
            return dict(
                stats=stats,
                results=results,
                device=a.device,
                engine=a.engine,
                size=[width, height],
                file=str(out),
            )
        finally:
            browser.close()
