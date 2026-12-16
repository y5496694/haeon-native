"""Build the drop-test scene using only Haeon project data."""

import json
import re
import sys
from pathlib import Path

dest = Path(sys.argv[1])
dest.mkdir(parents=True, exist_ok=True)
if any(dest.iterdir()):
    raise SystemExit("Choose an empty directory")
materials = {
    "slate": dict(color="#333d47", style="stone", scale=0.7),
    "steel": dict(color="#63757d", metal=0.7, roughness=0.33),
    "black": dict(color="#13232e", metal=0.57, roughness=0.32),
    "ivory": dict(color="#f0dfbe", metal=0.18, roughness=0.32),
    "orange": dict(color="#ff5721", metal=0.38, roughness=0.29),
    "teal": dict(color="#0a9c99", metal=0.45, roughness=0.24),
    "light": dict(color="#85eaff", glow=3.6),
    "signal": dict(color="#ff871c", glow=2.3),
    "chalk": dict(color="#748991", glow=0.12),
}
entities = {}


def box(key, pos, size, mat, solid=False, **opts):
    entities[key] = dict(kind="box", at=pos, size=size, mat=mat, body="static" if solid else "none", **opts)


box("floor", [0, -0.5, 0], [36, 1, 40], "slate", True)
for i in range(-16, 17):
    box(f"tile_x{i + 16}", [i, 0.002, 0], [0.017, 0.002, 32], "chalk")
    box(f"tile_z{i + 16}", [0, 0.002, i], [32, 0.002, 0.017], "chalk")
for side, sgn in enumerate((-1, 1)):
    box(f"edge{side}", [sgn * 6.3, 0.23, 0], [0.31, 0.46, 11.7], "steel", True)
    box(f"rail{side}", [sgn * 6.3, 0.485, 0], [0.07, 0.055, 11.7], "light")
    box(f"fence{side}", [0, 0.23, sgn * 5.8], [12.6, 0.46, 0.31], "black", True)
    box(f"line{side}", [0, 0.48, sgn * 5.8], [12.5, 0.055, 0.05], "signal")
    for j in range(6):
        p = sgn * (7.8 + j * 1.6)
        z = -5 - j * 1.8
        box(f"pylon{side}_{j}", [p, 6, z], [1.6, 12, 1.6], "black", True)
        box(f"strip{side}_{j}", [p - sgn * 0.63, 6, z + 0.82], [0.09, 11.8, 0.05], "light")
        for k in range(5):
            box(f"plate{side}_{j}_{k}", [p, 1 + k * 2.35, z + 0.8], [0.82, 2.1, 0.1], "steel")
    for j in range(7):
        box(
            f"guide{side}_{j}",
            [sgn * (2.3 + 0.42 * j), 0.01, 6.46],
            [0.22, 0.01, 0.68],
            "orange",
            rot=[0, sgn * 35, 0],
        )
    entities[f"light{side}"] = dict(
        kind="light", at=[sgn * 4, 4, 2], range=8, energy=5, color=["#52e3ff", "#ff8440"][side]
    )
box("back", [0, 5, -12], [34, 12, 1], "slate", True)
for i in range(18):
    x = -12.75 + i * 1.5
    box(f"baffle{i}", [x, 5, -11.3], [1.39, 11, 0.45], "black" if i % 2 else "steel")
    box(f"dash{i}", [x, 1.4, -11.05], [1.33, 0.044, 0.04], "light")
for i in range(4):
    entities[f"halo{i}"] = dict(
        kind="ring",
        mat="signal" if i % 2 else "steel",
        at=[0, 4.7, -10.7],
        rot=[90, 0, 0],
        size=[6.7 - i * 0.39, 0.058, 6.7],
        sides=96,
    )
for i in range(10):
    for j in range(4):
        entities[f"block_{i}_{j}"] = dict(
            prefab="block",
            at=[(i - 4.5) * 0.88, 0.413 + j * 0.828, 0],
            mat=["ivory", "teal", "orange"][(i // 2 + j) % 3],
        )
box("tray", [0, 5.76, 0], [10.3, 0.17, 1.65], "steel", True)
for i in range(7):
    entities[f"orb{i}"] = dict(
        prefab="ball", at=[(i - 3) * 1.38, 6.5, 0.18 if i % 2 else -0.2], mat="orange" if i % 2 else "ivory"
    )
    entities[f"hook{i}"] = dict(
        kind="ring", mat="light", at=[(i - 3) * 1.38, 7.35, 0], size=[1.02, 0.038, 1.02], sides=48
    )
game = dict(
    format=1,
    title="FOUNDRY  /  Material lab",
    assets={},
    materials=materials,
    entities=entities,
    world=dict(
        spawn=[0, 0.05, 12.2],
        eye=2.7,
        look=[3, 0],
        fov=51,
        gravity=14,
        substeps=4,
        iterations=14,
        sun=[-0.6, 0.81, 0.47],
        energy=2.65,
        ambient="#b5cfed",
        fill=0.58,
        zenith="#1d3547",
        horizon="#7da6b2",
        mist="#587288",
        fog=0.007,
        clouds=0.3,
        contrast=1.12,
    ),
    hud=dict(
        chapter="F O U N D R Y     /     0 2",
        objective="F 키로 지지대를 해제하세요",
        reticle=False,
        compass=False,
        location="강체 47개    /    중력 실험",
        help="F   낙하       R   초기화       P   일시 정지       F1   화면 표시",
    ),
    prefabs=dict(
        block=dict(
            kind="box",
            size=[0.82, 0.82, 0.82],
            mass=1,
            body="rigid",
            friction=0.69,
            restitution=0.04,
            drag=0.11,
        ),
        ball=dict(
            kind="ball",
            size=[1.22, 1.22, 1.22],
            sides=40,
            body="rigid",
            mass=8,
            restitution=0.31,
            friction=0.46,
        ),
    ),
    cells={},
    state=dict(released=False, impact=False, elapsed=False),
    bindings={"F": "release"},
    rules={
        "release": dict(
            on="release",
            once=True,
            actions=[
                dict(op="disable", id="tray"),
                dict(op="set", key="released", value=True),
                dict(op="objective", text="낙하 실험 진행 중"),
                dict(op="after", event="elapsed", frames=240),
            ],
        ),
        "impact": dict(
            on="contact",
            target="orb3",
            when=dict(released=True),
            once=True,
            actions=[
                dict(op="set", key="impact", value=True),
                dict(op="message", text="중앙 구체 접촉 감지", seconds=1.5),
            ],
        ),
        "elapsed": dict(
            on="elapsed",
            actions=[
                dict(op="set", key="elapsed", value=True),
                dict(op="objective", text="R 키로 다시 실험하세요"),
            ],
        ),
    },
)
route = [
    dict(op="step", frames=45),
    dict(op="assert", check={"snapshot.state.released": False, "physics.dynamic": 47}),
    dict(op="step", buttons=["F"], frames=55),
    dict(op="assert", check={"snapshot.state.impact": True, "snapshot.hidden.tray": True}),
    dict(op="step", frames=205),
    dict(op="assert", check={"snapshot.state.elapsed": True}),
    dict(op="inspect", id="orb3"),
]
for name, doc in [("project", game), ("route", route)]:
    formatted = json.dumps(doc, ensure_ascii=False, indent=2)
    # Keep numeric transforms on one line for readable scene diffs.
    formatted = re.sub(
        r"\[\s*-?\d[\d.,\sEe+-]*\]",
        lambda m: "[" + " ".join(m.group()[1:-1].split()) + "]",
        formatted,
    )
    (dest / (name + ".json")).write_text(formatted + "\n", encoding="utf8")
