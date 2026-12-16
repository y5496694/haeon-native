"""Parametric daylight gallery for direct vs multi-bounce lighting comparisons."""

import json
import sys
from pathlib import Path

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
things = {}


def add(name, kind, at, size, mat, **kw):
    things[name] = dict(kind=kind, at=at, size=size, mat=mat, **kw)


materials = {
    "tile": dict(color="#756f65", roughness=0.21, metal=0.33),
    "stone": dict(color="#b9a892", roughness=0.63, style="stone", scale=1.35),
    "warm": dict(color="#d3b086", roughness=0.52),
    "clay": dict(color="#a4492b", roughness=0.39),
    "bronze": dict(color="#c88143", roughness=0.24, metal=0.94),
    "silver": dict(color="#dddeda", roughness=0.11, metal=0.98),
    "gold": dict(color="#eaba62", roughness=0.14, metal=0.97),
    "dark": dict(color="#202528", roughness=0.27, metal=0.41),
    "chalk": dict(color="#e9ddc9", roughness=0.41),
    "line": dict(color="#ffcc7f", glow=3),
}
add("base", "box", [0, -0.15, 0], [18, 0.25, 24], "dark", body="static")
for x in range(-4, 5):
    for z in range(-4, 5):
        add(f"tile{x}_{z}", "box", [2 * x, -0.022, 2 * z], [1.992, 0.04, 1.992], "tile")
add("back", "box", [0, 3, -5], [16, 7, 0.22], "stone", body="static")
add("wall", "box", [5, 3, 0], [0.4, 7, 14], "warm", body="static")
add("roof", "box", [1, 6, 0], [9, 0.18, 16], "chalk", body="static")
for j in range(15):
    add(
        "rail" + str(j),
        "box",
        [-4.05, 2.97, j * 0.86 - 5],
        [0.46, 6, 0.115],
        "bronze",
        rot=[0, 18, 0],
        body="static",
    )
for j in range(37):
    add("inlay" + str(j), "box", [j * 0.16 - 1, 3, -4.77], [0.085, 6, 0.18], "clay")
for j in range(8):
    add("joist" + str(j), "box", [0, 5.72, j * 1.5 - 5], [9, 0.32, 0.14], "dark")
for j in range(3):
    x, z = [(-1.55, 0.3), (0.18, -0.55), (1.85, 0.08)][j]
    h = [0.48, 0.89, 0.33][j]
    dia = [1.07, 1.46, 0.96][j]
    add(
        f"pod{j}",
        "column",
        [x, h / 2, z],
        [1.55, h, 1.55],
        "chalk",
        sides=80,
        body="static",
        hitbox=[1.35, h, 1.35],
    )
    add(f"band{j}", "column", [x, h - 0.04, z], [1.564, 0.035, 1.564], "bronze", sides=80)
    add(
        f"globe{j}",
        "ball",
        [x, h + dia / 2, z],
        [dia] * 3,
        ["clay", "gold", "silver"][j],
        sides=96,
        body="static",
    )
for k in range(4):
    d = 2.42 + k * 0.34
    add(
        f"orbit{k}",
        "ring",
        [0.18, 1.64, -1.72 - k * 0.31],
        [d, 0.038, d],
        "bronze" if k % 2 else "gold",
        sides=144,
        rot=[90, 4 + k * 9, 0],
    )
for j in range(5):
    add(f"step{j}", "box", [2.38, 0.12 * j, -2.12 - j * 0.5], [4, 0.24, 0.5], "stone", body="static")
add("strip", "box", [0, 3.79, -4.6], [9, 0.03, 0.075], "line")
add("guide", "light", [1, 3, -3], [1] * 3, "line", color="#fc9963", range=5, energy=1.2)
doc = dict(
    format=1,
    title="ATRIUM  /  Daylight study",
    materials=materials,
    entities=things,
    hud=dict(chapter="03    /    GALLERY", objective="Daylight study"),
    world=dict(
        spawn=[-1.34, 0.015, 5.0],
        look=[-6, -16],
        eye=1.78,
        fov=44,
        sun=[-1, 0.68, 0.13],
        energy=2.76,
        exposure=0.85,
        sunlight="#ffe4c0",
        ambient="#bbcae2",
        zenith="#7f9fcd",
        horizon="#fff4dc",
        fill=0.68,
        fog=0.002,
    ),
)
(out / "project.json").write_text(json.dumps(doc, indent=2) + "\n", encoding="utf8")
(out / "route.json").write_text(
    '[{"op":"step","frames":12},{"op":"assert","check":{"grounded":true}}]\n', encoding="utf8"
)
