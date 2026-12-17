"""Build the offline Haeon Native summon player."""

from pathlib import Path
import base64, json, sys

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT.parents[1]


def build(out):
    def b(p):
        return base64.b64encode(p.read_bytes()).decode()

    proj = json.loads((ROOT / "project.json").read_text(encoding="utf8"))

    def source(k):
        path = (ROOT / k).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError(f"Missing asset {k}")
        return path

    files = {
        k: b(source(k))
        for k in [
            *proj["assets"].values(),
            "assets/sky.png",
            "assets/haryeon.png",
            "assets/score.mp3",
        ]
    }
    files["game.json"] = base64.b64encode(
        json.dumps(proj, ensure_ascii=False).encode("utf8")
    ).decode()
    text = (ROOT / "index.html").read_text(encoding="utf8")
    sections = {
        "ENGINE": (ENGINE / "bin/web/haeon.js").read_text(encoding="utf8"),
        "CORE": (ENGINE / "web/core.js")
        .read_text(encoding="utf8")
        .replace("export ", ""),
        "WASM": b(ENGINE / "bin/web/haeon.wasm"),
        "FILES": json.dumps(files),
        "PLAYER": "\n".join(
            (ROOT / n).read_text(encoding="utf8")
            for n in ("actor.js", "effects.js", "player.js")
        ),
    }
    for tag, content in sections.items():
        text = text.replace("@@" + tag + "@@", content)
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf8")
    return dict(
        file=str(out),
        bytes=out.stat().st_size,
        frames=proj["sequences"]["invitation"]["length"],
        fps=60,
    )


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1])))
