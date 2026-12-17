"""Semantic validation and optional sprite-sheet extraction."""

from spec import Invalid, require


def validate_media(root, game, refs):
    def movable(name):
        item = game["entities"].get(name, {})
        require(
            item and not item.get("paged") and item.get("body", "none") == "none" and "parts" not in item,
            "Expected resident nonphysical actor " + name,
        )

    for name, s in game.get("sequences", {}).items():

        def track(keys):
            times = [k["time"] for k in keys]
            require(
                times[0] == 0 and sorted(set(times)) == times and times[-1] <= s["length"],
                name + " keys need ordered unique times from zero",
            )

        track(s["keys"])
        if "track" in s:
            require(s["track"] in game["entities"], "Unknown camera target")
        else:
            require(all(k["at"] != k["focus"] for k in s["keys"]), "Camera cannot focus on itself")
        for actor, keys in s.get("actors", {}).items():
            movable(actor)
            track(keys)
        for cue in s.get("events", []):
            require(cue["time"] <= s["length"], "Event after sequence")
        for cue in s.get("subtitles", []):
            require(cue["time"] < cue["until"] <= s["length"] + 1, "Invalid caption")
    if "circuit" in game:
        import math

        c = game["circuit"]
        ids = [c["chassis"], c["lamps"], c["contact"], *c["wheels"]]
        require(
            len(ids) == len(set(ids)) == 7 and "plane" not in game and "gallery" not in game,
            "Circuit requires a chassis, lamps, contact and four wheels",
        )
        if "cockpit" in c:
            require(len(c["cockpit"]) == 4, "Cockpit needs cabin, steering wheel and two needles")
            ids.extend(c["cockpit"])
        if "ghost" in c:
            ids.append(c["ghost"])
        require(len(set(ids)) == len(ids), "Duplicate vehicle part")
        for i in ids:
            movable(i)
        require(
            3 <= c["halfWidth"] <= 30
            and 1 <= c["laps"] <= 99
            and 0.05 <= c["radius"] <= 2
            and 1 <= c["wheelbase"] <= 7
            and 0.3 <= c["track"] <= 5,
            "Invalid circuit dimensions",
        )
        points = c["path"]
        require(len(points) >= 32, "Circuit requires at least 32 samples")
        for a, b in zip(points, points[1:] + points[:1]):
            require(
                0.5 <= math.hypot(a[0] - b[0], a[2] - b[2]) <= 12,
                "Use a closed path of samples spaced 0.5 to 12 m apart",
            )
    if "gallery" in game:
        g = game["gallery"]
        ids = g["rigs"] + g["cells"] + g["targets"] + [g["pulse"]] + ([g["wave"]] if "wave" in g else [])
        require(
            len(set(ids)) == len(ids) and len(g["rigs"]) == len(g["cells"]) > 0 and g["targets"],
            "Expected unique paired instruments and targets",
        )
        for i in ids:
            movable(i)
        require("plane" not in game, "Gallery requires a 3D scene")
    if "plane" not in game:
        return
    p = game["plane"]

    def dimensions(v, limit=2048):
        require(all(int(x) == x and 1 <= x <= limit for x in v), "Invalid grid dimensions")

    dimensions(p["size"], 2048 // p["ppu"])
    require(all(0.05 <= x <= 32 for x in p.get("body", [0.7, 1])), "Invalid avatar size")
    sprites = p["sprites"]

    def sprite(key):
        require(key in sprites, "Missing sprite " + key)

    for key in ("hero", "walk", "air"):
        if key in p:
            sprite(p[key])
    palette = p.get("palette", {})
    for table in (palette, p["tiles"]):
        require(all(len(c) == 1 for c in table), "Glyphs require one ASCII key")
    total = 0
    for s in sprites.values():
        require(("frames" in s) != ("asset" in s), "Choose frames or image")
        if "asset" in s:
            try:
                from PIL import Image
            except ImportError:
                raise Invalid("Install Pillow to import sprite sheets") from None
            key = s["asset"]
            require(key in refs and game["assets"][key].endswith(".png"), "Expected PNG sprite sheet")
            with Image.open(root / game["assets"][key]) as im:
                dimensions(im.size)
                dimensions(s.get("cell", im.size))
                w, h = map(int, s.get("cell", im.size))
                require(
                    im.width % w == im.height % h == 0 and im.width * im.height <= 1048576,
                    "Invalid sheet grid",
                )
                total += im.width * im.height
                raw = im.convert("RGBA").tobytes()
                s["pixels"] = [
                    [raw[j : j + 4 * w].hex() for j in range(start, start + h * 4 * im.width, 4 * im.width)]
                    for y in range(0, im.height, h)
                    for x in range(0, im.width, w)
                    for start in [4 * (y * im.width + x)]
                ]
        else:
            for frame in s["frames"]:
                w = len(frame[0])
                dimensions([w, len(frame)])
                total += w * len(frame)
                require(
                    all(len(row) == w and set(row) <= set(palette) | {"."} for row in frame),
                    "Invalid sprite row",
                )
                require(
                    len(frame) == len(s["frames"][0]) and w == len(s["frames"][0][0]), "Frame size mismatch"
                )
        require(total <= 2097152, "Sprite budget exceeded")
    for tile in p["tiles"].values():
        sprite(tile["sprite"])
    width = len(p["map"][0])
    require(
        1 <= width <= 2048
        and all(len(row) == width and set(row) <= set(p["tiles"]) | {"."} for row in p["map"]),
        "Invalid tile map",
    )
    for a in p.get("actors", {}).values():
        sprite(a["sprite"])
        require(all(0.05 <= x <= 4096 for x in a["size"]), "Actor dimensions invalid")
        require(
            not a.get("repeat") or (not a.get("solid") and "event" not in a), "Repeated actors are scenery"
        )
