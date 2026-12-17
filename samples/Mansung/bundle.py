import json, base64, sys
from pathlib import Path

root = Path(__file__).resolve().parent


def build(dest):
    dest = Path(dest)

    def read(name):
        return (root / "flight" / name).read_text(encoding="utf-8-sig")

    page = read("index.html")
    files = {
        k: base64.b64encode((root / "gen" / k).read_bytes()).decode()
        for k in "ao.gz school.gz relief.gz trees.gz school.hit red_brick_03.jpg red_brick_03_nor.jpg concrete_wall_004.jpg asphalt_02.jpg grass_path_2.jpg flight.wasm sky.jpg campus.jpg canopy.png grit.jpg".split()
    }
    for key, s in [
        ("__VS__", json.dumps(read("terrain.vert"))),
        ("__FS__", json.dumps(read("terrain.frag"))),
        ("__JS__", read("fly.js") + "\n" + read("controls.js")),
        ("__FILES__", json.dumps(files)),
    ]:
        page = page.replace(key, s)
    dest.write_text(page, encoding="utf8")
    return dict(file=str(dest.resolve()), bytes=dest.stat().st_size)


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1])))
