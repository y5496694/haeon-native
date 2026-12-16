"""Drive a real browser through Foundry's two portals on a disposable roaming server."""

import argparse
import json
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright
from test_network import BASE, Multiplayer, cli


def play(folder, game, channel, capture):
    db = folder / "trip.db"
    server = cli(
        "serve",
        game,
        "--shards",
        2,
        "--players",
        8,
        "--store",
        db,
        "--roaming",
        "--portals",
        BASE / "examples/portals.json",
    )
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                channel=channel, headless=True, args=["--disable-background-networking", "--no-first-run"]
            )
            try:
                page = browser.new_page(
                    viewport={"width": 960, "height": 540}, is_mobile=True, has_touch=True
                )
                errors = []
                connections = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("websocket", lambda ws: connections.append(ws))
                page.goto(server["url"] + "?shard=0")
                page.wait_for_function("!!window.haeon")
                page.locator("#play").click()
                states = []
                for dest in (0, 1, 0):
                    if states:
                        page.keyboard.down("w")
                    page.wait_for_function("z=>haeon.stats().zone===z", arg=dest, timeout=16000)
                    page.keyboard.up("w")
                    stats = page.evaluate("haeon.stats()")
                    states.append(dict(zone=stats["zone"], eye=stats["eye"], error=stats["glError"]))
                    assert stats["glError"] == 0
                    if dest == 1 and capture:
                        page.screenshot(path=capture)
                assert not errors, errors
                assert len(connections) == 1 and not connections[0].is_closed()
            finally:
                browser.close()
    finally:
        cli("server", server["session"], "--stop")
    report = cli("storage", db)
    assert report["transfers"] == 2 and report["profiles_by_shard"] == [1, 0], report
    print(json.dumps(dict(socket_count=len(connections), route=states, transfers=report["transfers"])))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("game", type=Path)
    p.add_argument("--channel", default="chrome")
    p.add_argument("--capture")
    args = p.parse_args()
    Multiplayer.workers = 2
    with tempfile.TemporaryDirectory(dir=args.game.resolve().parent) as folder:
        play(Path(folder), args.game.resolve(), args.channel, args.capture)
