"""Offline stock motion library. Searches never make network requests."""

import gzip
import hashlib
import json
import math
import re
import tempfile
from pathlib import Path
from urllib.request import urlopen

from spec import require

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "motion"
SOURCE = "https://mocap.cs.cmu.edu/subjects"
STARTER = ("140_06", "07_01", "09_01", "16_01", "05_02", "15_06", "105_18")
TAGS = {
    "조심걷기": "carefulwalk",
    "두리번": "lookingaround",
    "대기": "idle",
    "걷기": "walk",
    "걷다": "walk",
    "달리기": "run",
    "달리다": "run",
    "달리": "run",
    "뛰기": "run",
    "점프": "jump",
    "도약": "jump",
    "춤": "dance",
    "무용": "dance",
    "춤추기": "dance",
    "피루엣": "pirouette",
    "회전": "pirouette|spin|turn",
    "돌기": "pirouette|spin|turn",
    "손": "hand|reach|arm",
    "팔": "arm|reach",
    "뻗기": "reach",
    "뻗다": "reach",
    "잡기": "catch|grab",
    "발차기": "kick",
    "넘어지기": "fall",
    "공격": "punch|kick|strike",
    "앉기": "sit",
    "일어서기": "stand",
    "축구": "soccer",
    "농구": "basketball",
    "계단": "stair|step",
    "복싱": "boxing|punch",
    "인사": "wav|greet|bow",
    "옆으로": "side",
    "뒤로": "back",
    "왼쪽": "left",
    "오른쪽": "right",
    "공중제비": "flip",
    "수영": "swim",
}


def arguments(add):
    add(
        "action",
        choices=[
            "list",
            "search",
            "info",
            "import",
            "fetch",
            "sample",
            "export",
            "apply",
            "verify",
        ],
    )
    add("query", nargs="?", help="Clip ID, or search words in Korean or English")
    add(
        "--library",
        help="User library directory, defaults to .haeon/mocap under working directory",
    )
    add("--source", help="Directory containing matching CMU ASF and AMC files")
    add("--limit", type=int, default=20)
    add("--offset", type=int, default=0)
    add("--start", type=float, default=0, help="Start/sample time in seconds")
    add("--end", type=float, help="End in seconds, inclusive")
    add(
        "--fps",
        type=int,
        choices=[30, 60, 120],
        help="Output rate, at most the source rate",
    )
    add("--in-place", action="store_true", help="Remove the horizontal root trajectory")
    add(
        "--mapping",
        help="JSON file mapping the Haeon T-pose joint names to matching model bones",
    )
    add("--model", help="Rigged Haryeon-compatible .glb for apply")
    add("--name", help="New clip name in the destination GLB")
    add("--out", help="New .bvh, .json, or .glb output")


def catalog():
    return json.loads((DIR / "cmu.json").read_text(encoding="utf8"))


def hashes():
    return json.loads((DIR / "stock.json").read_text(encoding="utf8"))


def src_paths(name):
    sub = name.split("_")[0]
    return {x: f"{SOURCE}/{sub}/{x}" for x in (sub + ".asf", name + ".amc")}


def create(base, name, hz):
    from acclaim import encode

    nodes, rows = encode(base, name)
    files = {
        f: hashlib.sha256((base / f).read_bytes()).hexdigest() for f in src_paths(name)
    }
    payload = dict(
        format=1,
        id=name,
        hz=hz,
        units="m",
        axes="Y-up",
        order="ZXY",
        joints=nodes,
        frames=rows,
        sha256=files,
    )
    return gzip.compress(
        json.dumps(payload, allow_nan=False, separators=(",", ":")).encode(),
        compresslevel=6,
        mtime=0,
    )


def read(path, name, hz):
    data = path.read_bytes()
    if name in STARTER:
        require(
            hashlib.sha256(data).hexdigest() == hashes()[name],
            "Stock mocap checksum mismatch",
        )
    with gzip.open(path, "rb") as f:
        raw = f.read(128 * 1024 * 1024 + 1)
    require(len(raw) <= 128 * 1024 * 1024, "Motion file too large")
    obj = json.loads(raw)
    require(
        obj["format"] == 1
        and obj["id"] == name
        and obj["hz"] == hz
        and obj["order"] == "ZXY",
        "Invalid clip header",
    )
    joints = obj["joints"]
    seen = set()
    for j in joints:
        require(
            re.fullmatch(r"[a-zA-Z0-9_]+", j["name"])
            and j["name"] not in seen
            and (
                j["parent"] in seen
                if seen
                else j["name"] == "root" and j["parent"] is None
            ),
            "Invalid skeleton",
        )
        for key in ["offset", "tip"]:
            require(
                len(j[key]) == 3 and all(math.isfinite(x) for x in j[key]),
                "Bad joint vector",
            )
        seen.add(j["name"])
    require(0 < len(joints) <= 128 and len(obj["frames"]) >= 2, "Empty clip")
    require(
        all(
            len(v) == 3 * (len(joints) + 1) and all(math.isfinite(k) for k in v)
            for v in obj["frames"]
        ),
        "Invalid pose",
    )
    return obj


def meta(take):
    return dict(
        frames=len(take["frames"]),
        duration=(len(take["frames"]) - 1) / take["hz"],
        joints=len(take["joints"]),
        sourceSHA256=take["sha256"],
    )


def bvh(joints, frames, hz):
    lines = ["HIERARCHY"]

    def vector(v):
        return " ".join(str(x) for x in v)

    def walk(j, pad):
        lines.extend(
            [
                pad + ("JOINT " if pad else "ROOT ") + j["name"],
                pad + "{",
                pad + "  OFFSET " + vector(j["offset"]),
                pad
                + "  CHANNELS "
                + ("3 " if pad else "6 Xposition Yposition Zposition ")
                + "Zrotation Xrotation Yrotation",
            ]
        )
        kids = [item for item in joints if item["parent"] == j["name"]]
        for child in kids:
            walk(child, pad + "  ")
        if not kids:
            lines.extend(
                [
                    pad + "  End Site",
                    pad + "  {",
                    pad + "    OFFSET " + vector(j["tip"]),
                    pad + "  }",
                ]
            )
        lines.append(pad + "}")

    walk(joints[0], "")
    lines.extend(["MOTION", f"Frames: {len(frames)}", f"Frame Time: {1 / hz:.12f}"])
    lines.extend(map(vector, frames))
    return ("\n".join(lines) + "\n").encode()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)


def install(a, desc, out):
    name = desc["id"]
    with tempfile.TemporaryDirectory(prefix="haeon-mocap-") as temp:
        if a.action == "fetch":
            base = Path(temp)
            for file, url in src_paths(name).items():
                cap = 1048576 if file.endswith(".asf") else 32 * 1024 * 1024
                with urlopen(url, timeout=35) as response:
                    require(
                        response.url.startswith(SOURCE + "/"), "Unexpected motion host"
                    )
                    body = response.read(cap + 1)
                require(
                    len(body) <= cap and b"<html" not in body[:512].lower(),
                    "Invalid motion source",
                )
                (base / file).write_bytes(body)
        else:
            require(a.source, "import needs --source DIR")
            base = Path(a.source)
        data = create(base, name, desc["hz"])
        test = Path(temp) / "candidate.gz"
        test.write_bytes(data)
        result = meta(read(test, name, desc["hz"]))
        write(out, data)
        return {
            **desc,
            **result,
            "installed": True,
            "library": str(out.parent),
            "added": True,
        }


def command(a):
    index = catalog()
    pool = Path(a.library) if a.library else Path.cwd() / ".haeon" / "mocap"

    def path(n):
        return (DIR / "stock" if n in STARTER else pool) / (n + ".json.gz")

    def describe(n):
        return dict(
            id=n,
            title=index[n][0],
            hz=index[n][1],
            builtIn=n in STARTER,
            installed=path(n).is_file(),
        )

    if a.action in ("list", "search"):
        require(1 <= a.limit <= 200 and a.offset >= 0, "limit 1..200, offset >= 0")
        tokens = (
            (a.query or "")
            .casefold()
            .replace("손뻗기", "reach")
            .replace("팔뻗기", "reach")
            .split()
        )

        def match(n):
            text = n + " " + index[n][0].casefold()
            return all(
                any(p in text for p in TAGS.get(word, word).split("|"))
                for word in tokens
            )

        ids = [n for n in index if match(n)]
        ids.sort(key=lambda k: (not path(k).is_file(), k))
        if a.action == "list":
            ids = [n for n in ids if path(n).is_file()]
        return dict(
            total=len(ids),
            catalogSize=len(index),
            offset=a.offset,
            items=[describe(n) for n in ids[a.offset : a.offset + a.limit]],
        )
    if a.action == "verify" and not a.query:
        names = [n for n in index if n in STARTER or path(n).is_file()]
        return dict(
            verified=len(names),
            items=[
                dict(**describe(n), **meta(read(path(n), n, index[n][1])))
                for n in names
            ],
        )
    n = a.query
    require(n in index, "Use a CMU trial ID from mocap search")
    desc = describe(n)
    file = path(n)
    if a.action in ("fetch", "import"):
        if file.is_file():
            return dict(**desc, **meta(read(file, n, desc["hz"])), added=False)
        return install(a, desc, file)
    if a.action == "info" and not desc["installed"]:
        return dict(**desc, urls=src_paths(n))
    require(
        file.is_file(),
        f"Motion is not installed. Run mocap fetch {n} or mocap import {n} --source DIR",
    )
    take = read(file, n, desc["hz"])
    if a.action in ("info", "verify"):
        return dict(
            **desc,
            **meta(take),
            urls=src_paths(n),
            bones=[j["name"] for j in take["joints"]],
        )
    fps = a.fps or take["hz"]
    require(fps <= take["hz"], "Requested rate exceeds capture frequency")
    rows = take["frames"]
    last = (len(rows) - 1) / take["hz"]
    end = last if a.end is None else a.end
    require(0 <= a.start <= end <= last + 1.0e-7, "Invalid time range in seconds")
    first = round(a.start * take["hz"])
    selected = rows[first : round(end * take["hz"]) + 1 : take["hz"] // fps]
    if a.in_place:
        for row in selected:
            row[0] = row[2] = 0.0
    if a.action == "sample":
        frame = selected[0]
        return dict(
            **desc,
            frame=first + 1,
            seconds=first / take["hz"],
            rootMeters=frame[:3],
            order="ZXY",
            degrees={
                j["name"]: frame[3 + i * 3 : 6 + i * 3]
                for i, j in enumerate(take["joints"])
            },
        )
    require(a.out and len(selected) >= 2, "Specify --out and at least two frames")
    out = Path(a.out)
    suffix = out.suffix.lower()
    result = {}
    if a.action == "apply":
        from motion_glb import attach

        require(suffix == ".glb" and a.model, "apply needs --model a.glb --out b.glb")
        label = a.name or "CMU_" + n
        names = (
            json.loads(Path(a.mapping).read_text(encoding="utf8"))
            if a.mapping
            else None
        )
        content = attach(Path(a.model), label, take["joints"], selected, fps, names)
        result["clip"] = label
    elif suffix == ".bvh":
        content = bvh(take["joints"], selected, fps)
    else:
        require(suffix == ".json", "export needs .bvh or .json")
        content = json.dumps(
            dict(take, frames=selected, hz=fps, sourceStart=first + 1),
            separators=(",", ":"),
        ).encode()
    write(out, content)
    return dict(
        **desc,
        **result,
        path=str(out.resolve()),
        outputHz=fps,
        frames=len(selected),
        bytes=len(content),
    )
