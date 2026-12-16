"""Generate the Atelier material study using the same baker as the CLI."""

import argparse
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "cli"))
from surfaces import install


def create(root):
    raw = json.loads((here / "Atrium" / "project.json").read_text("utf8"))
    root.mkdir(parents=True, exist_ok=False)
    raw["title"] = "ATELIER  /  Metal and glaze"
    raw["hud"] = {"chapter": "06    /    ATELIER", "objective": "Study the surfaces"}
    raw["world"].update(exposure=0.91, ambient="#bdccde", sunlight="#fff0d5", energy=3.4)
    for name, style, n, seed, k in [
        ("travertine", "marble", 256, 26, 1.0),
        ("oxide", "patina", 512, 34, 1.0),
        ("ceramic", "glaze", 256, 19, 1.0),
        ("paver", "slate", 256, 42, 1.0),
    ]:
        install(root, raw, name, style, n, seed, k, False)
    for ident, e in raw["entities"].items():
        if ident.startswith("pod"):
            e["mat"] = "travertine"
        if ident.startswith("tile"):
            e["mat"] = "paver"
        if e.get("mat") == "stone":
            e["mat"] = "travertine"
        if ident.startswith("inlay"):
            e["mat"] = "dark"
    raw["entities"]["globe0"].update(mat="ceramic", rot=[25, 12, 31])
    raw["entities"]["globe1"].update(mat="oxide", rot=[0, -18, 0])
    raw["entities"]["globe2"].update(mat="silver")
    raw["materials"]["bronze"]["color"] = "#bd803d"
    raw["materials"]["dark"]["color"] = "#162536"
    raw["materials"]["warm"]["color"] = "#a89686"
    (root / "project.json").write_text(json.dumps(raw, indent=2) + "\n", encoding="utf8")
    (root / "route.json").write_text((here / "Atrium" / "route.json").read_text("utf8"), encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    create(p.parse_args().out)
