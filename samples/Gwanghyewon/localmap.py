import numpy as np, json, math, os, xml.etree.ElementTree as ET, mercantile as mc, shapely as sh
from shapely.geometry import Point, Polygon, LineString, box
from pathlib import Path

lat, lon = 36.9923375, 127.4420746


def vec(x, y):
    return ((float(x) - lon) * 89022, (lat - float(y)) * 110977)


def proj(x, y, z):
    l = mc.ul(x, y, z)
    return vec(l.lng, l.lat)


def buildings():
    data = {}
    for p in sorted(Path(".").glob("buildings*.json")):
        _, z, x, y = p.stem.split("_")
        x, y, z = map(int, (x, y, z))
        d = json.loads(p.read_bytes())["building"]
        a = np.array(proj(x, y, z))
        s = (np.array(proj(x + 1, y + 1, z)) - a) / d["extent"]
        for feat in d["features"]:
            at = feat["properties"]
            shape = sh.geometry.shape(feat["geometry"])
            q = sh.transform(shape, lambda points: a + points * s).buffer(0)
            k = at.get("id", feat["id"])
            if k not in data or q.area > data[k][0].area:
                data[k] = q, at
    return list(data.values())


def osm(file="osm.xml"):
    d = ET.parse(file)

    def tags(e):
        return {x.attrib["k"]: x.attrib["v"] for x in e.findall("tag")}

    nodes = {
        n.attrib["id"]: vec(n.attrib["lon"], n.attrib["lat"]) for n in d.findall("node")
    }
    ways = []
    for w in d.findall("way"):
        pts = [
            nodes[nd.attrib["ref"]]
            for nd in w.findall("nd")
            if nd.attrib["ref"] in nodes
        ]
        if len(pts) > 1:
            ways.append((pts, tags(w)))
    return ways, [
        (nodes[n.attrib["id"]], tags(n))
        for n in d.findall("node")
        if n.find("tag") is not None
    ]


if __name__ == "__main__":
    print(proj(13992, 6377, 14))
    bs = buildings()
    print(len(bs), bs[0][1])
    for q, a in sorted(bs, key=lambda p: p[0].distance(Point(0, 0)))[:14]:
        print(np.round(q.bounds).astype(int), round(q.area), str(a)[:154])
    ws, ns = osm()
    print(
        [
            (np.round(pos).tolist(), tag["name"])
            for pos, tag in ns
            if "name" in tag and ("초등" in tag["name"] or "광혜원" in tag["name"])
        ][:12]
    )
    print(
        [
            (
                a.get("name"),
                a.get("highway"),
                np.round(LineString(pts).bounds).astype(int),
            )
            for pts, a in ws
            if LineString(pts).distance(Point(0, 0)) < 105
        ][:14]
    )
