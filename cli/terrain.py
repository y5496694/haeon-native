"""Spatial cook. Each page has a byte range in an immutable local shard."""

import json
import math
import shutil
import tempfile
from pathlib import Path

from spec import require


def highlands(side, density, seed):
    require(
        2 <= side <= 256 and 1 <= density <= 20000, "Use 2..256 tiles per side and 1..20000 tufts per tile."
    )
    return {
        "format": 1,
        "title": "Northfall",
        "world": {
            "spawn": [0, 12, 0],
            "look": [-12, -19],
            "sun": [0.75, 0.36, -1],
            "sunlight": "#ffe2ba",
            "zenith": "#426887",
            "horizon": "#fcddbc",
            "ambient": "#c7ddff",
            "mist": "#c3d3db",
            "fog": 0.006,
            "energy": 3.1,
            "fill": 0.62,
            "far": 490,
            "volume": 0.0015,
            "saturation": 0.95,
            "speed": 8,
            "sprint": 3,
            "kill_y": -40,
            "tile": 128,
            "rings": 2,
        },
        "landscape": {"side": side, "density": density, "seed": seed},
        "hud": {
            "chapter": "01   /   NORTHFALL",
            "objective": "Cross the highlands",
            "location": "Skerry Pass",
        },
        "materials": {
            "loam": {"color": "#888265", "style": "stone", "moss": 0.48, "scale": 0.45},
            "reed": {"color": "#a69c5f", "style": "leaf", "wind": 0.71},
            "basalt": {"color": "#62605e", "style": "stone", "moss": 0.4},
            "cedar": {"color": "#39554b", "style": "leaf", "wind": 0.07},
        },
        "entities": {},
        "rules": {},
        "assets": {},
        "state": {},
        "cells": {},
        "prefabs": {},
    }


def hills(x, z, size, cfg):
    suffix = f"_{x}_{z}"
    seed = cfg["seed"]
    pos = [x * size, 0, z * size]
    ground = "ridge" + suffix
    page = {
        ground: {
            "kind": "terrain",
            "size": [size, 22, size],
            "at": pos,
            "origin": pos,
            "frequency": 0.008,
            "seed": seed,
            "resolution": 48,
            "body": "static",
            "mat": "loam",
        }
    }
    for i, (mat, count, mesh, far, scale) in enumerate(
        [
            ("reed", cfg["density"], {"kind": "grass"}, 76, [0.4, 1.0]),
            ("basalt", 36, {"kind": "ball", "sides": 6, "size": [3.3, 2.2, 2.7]}, 215, [0.24, 2.2]),
            ("cedar", 90, {"kind": "fir"}, 325, [0.47, 1.8]),
        ]
    ):
        page[mat + suffix] = {
            "kind": "batch",
            "at": pos,
            "area": [size, 0, size],
            "count": count,
            "seed": (x * 129373 + z * 78157 + seed + i * 9949) & 0x7FFFFFFF,
            "scales": scale,
            "mesh": mesh,
            "mat": mat,
            "far": far,
            "shadow": mat != "reed",
            "conform": ground,
        }
    tree = page["cedar" + suffix]
    page["canopy" + suffix] = dict(tree, near=72, mesh={"kind": "fir", "coarse": True})
    tree["far"] = 72
    return page


def bake(game, base, directory="pages"):
    """Only the index stays resident. Generated tiles need no expanded authoring JSON."""
    size = game["world"].get("tile", 128)
    cfg = game.get("landscape")
    pages = {}
    for key, entity in list(game["entities"].items()):
        if not entity.get("paged"):
            continue
        p = entity.get("at", [0, 0, 0])
        cell = tuple(math.floor(p[i] / size + 0.5) for i in (0, 2))
        pages.setdefault(cell, {})[key] = entity
    if not cfg and not pages:
        return game
    result = dict(game, entities={k: e for k, e in game["entities"].items() if not e.get("paged")})
    target = Path(base) / directory
    stamp = target / "index.json"
    if not stamp.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(dir=target.parent))
        try:
            keys = set(pages)
            if cfg:
                axis = range(-(cfg["side"] // 2), (cfg["side"] + 1) // 2)
                keys.update((x, z) for x in axis for z in axis)
            require(len(keys) <= 65536, "More than 65536 spatial tiles")
            chunks, total, instances = {}, 0, 0
            coords = sorted(keys)
            for i in range(0, len(coords), 64):
                with (tmp / f"{i // 64}.hpk").open("wb") as pack:
                    for x, z in coords[i : i + 64]:
                        part = hills(x, z, size, cfg) if cfg and x in axis and z in axis else {}
                        part.update(pages.get((x, z), {}))
                        block = json.dumps(part, ensure_ascii=False, separators=(",", ":")).encode()
                        require(len(block) <= 64 * 1024 * 1024, "Split large spatial tiles below 64 MiB.")
                        chunks[f"{x},{z}"] = [i // 64, pack.tell(), len(block)]
                        pack.write(block)
                        total += len(block)
                        instances += sum(
                            e.get("count", len(e.get("instances", [])) or 1)
                            for k, e in part.items()
                            if not k.startswith("canopy_")
                        )
            stamp_data = {
                "chunks": chunks,
                "bytes": total,
                "instances": instances,
                "revision": game["revision"],
            }
            (tmp / "index.json").write_text(json.dumps(stamp_data, separators=(",", ":")), encoding="utf8")
            try:
                tmp.rename(target)
            except OSError:
                if not stamp.exists():
                    raise
        finally:
            if tmp.exists():
                shutil.rmtree(tmp)
    index = json.loads(stamp.read_text(encoding="utf8"))
    require(index["revision"] == game["revision"], "Stale spatial index")
    result["paging"] = {**index, "path": directory}
    return result


def cached(game, root):
    return bake(game, root, ".haeon/pages-v3/" + game["revision"])
