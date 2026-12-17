"""Haeon authoring schema and compiler. No external Python packages."""

import copy
import hashlib
import json
import math
import re
import struct
import wave
from pathlib import Path

VERSION = "0.13.2"
ID = r"^[a-zA-Z_][a-zA-Z0-9_-]{0,79}$"
FORMATS = {"virtual": [".hvg"], "image": [".png", ".jpg", ".jpeg"], "audio": [".wav"], "model": [".glb"]}
KINDS = "box ball column ring terrain grass water batch group particles light spot sound model marker virtual".split()
GEO = KINDS[:7]
ACTIONS = {
    "sequence": "name?:id time?:cursor silent?:bool",
    "actor2d": "actor:id at?:v2 visible?:bool sprite?:id",
    "tile2d": "col:int row:int tile:str",
    "launch2d": "speed:num",
    "set": "key:id value:scalar",
    "add": "key:id value:num",
    "enable": "id:id",
    "disable": "id:id",
    "warp": "at:v3 look?:v2",
    "checkpoint": "at?:v3",
    "objective": "text:str",
    "message": "text:str seconds?:pos",
    "emit": "event:id",
    "sound": "asset:id db?:num loop?:bool",
    "clip": "id:id clip:str fade?:ticks rate?:pos loop?:bool",
    "layer": "id:id clip?:str root?:joint rate?:pos weight?:unit additive?:bool loop?:bool",
    "blend": "id:id input:v2 phase?:unit drive?:bool",
    "match": "id:id velocity:v3 future?:v3 drive?:bool fade?:ticks",
    "morph": "id:id node:joint index:joint weight?:num fade?:ticks",
    "ik": "id:id root:joint mid:joint tip:joint target:v3 pole?:v3 weight?:unit",
    "impulse": "id:id vector:v3 at?:v3",
    "velocity": "id:id vector:v3 angular?:v3",
    "win": "",
    "place": "id:id at:v3 rot?:v3",
    "after": "event:id frames:ticks",
    "cancel": "event:id",
    "camera": "id?:id target?:id fov?:fov",
    "navigate": "id:id to:id speed:pos",
}
OPS = {
    "trial": "inputs:controls",
    "rival": "samples:ghostpath",
    **ACTIONS,
    "step": "buttons?:ids frames?:ticks move?:v2 look?:v2 jump?:bool use?:bool sprint?:bool",
    "audit": "",
    "pose": "id:id",
    "wind": "id:id enabled?:bool wind?:v3 gust?:v3 advance?:ticks",
    "geometry": "wait?:bool",
    "rt": "enabled:bool backend?:raymode textureMB?:texmem denoise?:filterpasses bounces?:raydepth accumulate?:samples",
    "trace": "path:str panorama?:bool denoise?:bool samples?:samples bounces?:bounces focus?:pos aperture?:nonneg seed?:int",
    "stream": "wait?:bool",
    "path": "at:v3 to:id",
    "look": "look:v2",
    "event": "event:id target?:id",
    "assert": "check:checks",
    "state": "",
    "sweep": "radius:pos distance?:pos origin?:v3 direction?:v3",
    "ray": "distance?:pos origin?:v3 direction?:v3",
    "contacts": "",
    "inspect": "id:id",
    "hud": "value:bool",
    "pause": "value:bool",
    "reset": "",
    "reload": "",
    "capture": "path:str warmup?:warmup",
    "benchmark": "frames?:ticks",
    "quit": "",
}
WORLD = """afterglow:bool toon:toon geometryIO:ioworkers rayTextureMB:texmem rayDenoise:filterpasses rayBackend:raymode rayBounces:raydepth rayAccumulate:samples playerSpawns:spawns spawnSpacing:pos geometryPages:pagecount pixelError:pos raytrace:bool rayRange:pos rayBudget:raybudget rayShadows:bool rayRoughness:unit tile:pos rings:rings environment:id ibl:nonneg spawn:v3 look:v2 gravity:pos radius:pos height:pos substeps:substeps iterations:iterations speed:pos sprint:pos jump:pos eye:pos far:pos fov:fov kill_y:num
sun:v3 clouds:unit zenith:color horizon:color sunlight:color ambient:color fill:nonneg energy:nonneg
shadows:bool fog:nonneg mist:color exposure:pos volume:nonneg scatter:unit contrast:pos saturation:nonneg bloom:nonneg"""
ENTITY = """blendSpace:blendSpace motionSet:motionSet animator:graph paged:bool origin:v3 prefab:id kind:kind at:v3 rot:v3 scale:size size:size sides:sides tip:nonneg mat:id shadow:bool
near:nonneg far:pos body:body ccd:bool mass:pos restitution:unit friction:nonneg drag:nonneg velocity:v3 angular:v3 hitbox:size offset:v3 parts:parts radius:pos prompt:str motion:motion
area:v3 count:count seed:int instances:instances mesh:shape scales:v2 resolution:res frequency:pos island:bool
lifetime:pos drift:v3 color:color range:pos angle:fov energy:nonneg asset:id db:num play:bool loop:bool clip:str"""
MATERIAL = """style:style color:color metal:unit roughness:unit glow:nonneg scale:pos texture:id normal:id orm:id
unlit:bool wind:nonneg amplitude:nonneg shallow:color moss:unit"""
HUD = "chapter:str objective:str location:str help:str compass:bool reticle:bool ending:str targets:ids count:hudcount counter:id"
TYPES = {
    "toon": "scope:scope shade:color ink:color rimColor:color outline:nonneg edge:num softness:pos highlight:nonneg bounce:nonneg rim:nonneg mix:unit",
    "sequence": "length:ticks keys:cameraKeys track:id actors:actorTracks events:cues subtitles:lines hold:bool lock:bool end:id",
    "cameraKey": "time:cursor at:v3 focus:v3 fov:fov roll:num curve:curve",
    "actorKey": "time:cursor at:v3 rot:v3 curve:curve",
    "cue": "time:cursor event:id",
    "line": "time:cursor until:ticks text:str",
    "plane": "mode:mode2 hero:id walk:id air:id body:v2 size:v2 ppu:ppu sky:color horizon:color palette:palette sprites:sprites map:grid tiles:tiles2 actors:actors2 fixed:bool",
    "sprite": "frames:frames2 ticks:ticks asset:id cell:v2",
    "tile": "sprite:id kind:tileKind",
    "actor2": "at:v2 size:v2 sprite:id shift:v2 period:ticks parallax:nonneg layer:int event:id use:bool solid:bool repeat:bool once:bool",
    "blendSpace": "points:blendPoints faces:blendFaces markers:markers",
    "blendPoint": "at:v2 clip:str",
    "marker": "phase:unit event:id",
    "motionSet": "root:joint joints:bones clips:clipNames stride:ticks poseWeight:nonneg velocityWeight:nonneg trajectoryWeight:pos",
    "transition": "when:state clip:str fade:ticks rate:pos loop:bool",
    "landscape": "side:tiles density:density seed:int",
    "gallery": "rigs:ids cells:ids targets:ids radius:pos capacity:count duration:ticks pulse:id wave:id",
    "circuit": "path:path halfWidth:pos laps:count chassis:id wheels:ids lamps:id contact:id cockpit:ids ghost:id wheelbase:pos track:pos radius:pos",
    "project": "circuit:circuit gallery:gallery plane:plane sequences:sequences landscape:landscape format:version title:str world:world hud:hud bindings:bindings assets:assets materials:materials prefabs:entities entities:entities cells:cells state:state rules:rules navigation:navigation",
    "world": WORLD,
    "hud": HUD,
    "entity": ENTITY,
    "material": MATERIAL,
    "waypoint": "at:v3 links:ids",
    "cell": "center:v3 radius:pos margin:nonneg entities:entities",
    "motion": "bob:num spin:v3 period:pos path:path phase:num face:bool",
    "rule": "on:id target:id once:bool when:state every:ticks actions:actions",
    "shape": "kind:geo size:size sides:sides tip:nonneg resolution:res frequency:pos island:bool seed:int",
}
REQUIRED = {
    "circuit": "path halfWidth laps chassis wheels lamps contact wheelbase track radius",
    "gallery": "rigs cells targets radius capacity duration pulse",
    "sequence": "length keys",
    "cameraKey": "time at focus fov",
    "actorKey": "time at rot",
    "cue": "time event",
    "line": "time until text",
    "plane": "mode hero size ppu sprites map tiles",
    "tile": "sprite kind",
    "actor2": "at size sprite",
    "blendSpace": "points faces",
    "blendPoint": "at clip",
    "marker": "phase event",
    "motionSet": "root joints clips",
    "transition": "clip",
    "landscape": "side density seed",
    "project": "format title world entities",
    "rule": "on actions",
    "cell": "center radius entities",
    "shape": "kind",
    "waypoint": "at links",
}
MAPS = {
    "sequences": "sequence",
    "actorTracks": "actorKeys",
    "sprites": "sprite",
    "palette": "color",
    "tiles2": "tile",
    "actors2": "actor2",
    "bindings": "id",
    "navigation": "waypoint",
    "assets": "str",
    "entities": "entity",
    "materials": "material",
    "cells": "cell",
    "rules": "rule",
    "state": "scalar",
    "checks": "test",
}
LISTS = {
    "cameraKeys": ("cameraKey", 1, 4096),
    "actorKeys": ("actorKey", 1, 4096),
    "cues": ("cue", 0, 4096),
    "lines": ("line", 0, 4096),
    "grid": ("str", 1, 2048),
    "frames2": ("grid", 1, 512),
    "blendPoints": ("blendPoint", 3, 256),
    "blendFaces": ("blendFace", 1, 512),
    "blendFace": ("joint", 3, 3),
    "markers": ("marker", 0, 128),
    "spawns": ("v3", 1, 512),
    "bones": ("joint", 1, 32),
    "clipNames": ("str", 1, 128),
    "graph": ("transition", 1, 128),
    "actions": ("action", 1, 1000),
    "parts": ("entity", 0, 10000),
    "path": ("v3", 2, 10000),
    "controls": ("v4", 1, 36000),
    "ghostpath": ("v5", 0, 6100),
    "instances": ("tx", 1, 250000),
    "ids": ("id", 0, 500),
    "ops": ("op", 0, 10000),
}
LIMITS = {
    "cursor": (0, 216000),
    "ppu": (4, 128),
    "joint": (0, 65535),
    "pagecount": (1, 4096),
    "raybudget": (1, 1000000),
    "raydepth": (0, 6),
    "warmup": (0, 4095),
    "texmem": (1, 1024),
    "ioworkers": (0, 8),
    "filterpasses": (0, 2),
    "samples": (1, 4096),
    "bounces": (1, 16),
    "rings": (1, 4),
    "tiles": (2, 256),
    "density": (1, 20000),
    "substeps": (1, 16),
    "iterations": (1, 64),
    "ticks": (1, 216000),
    "count": (1, 250000),
    "sides": (3, 256),
    "res": (2, 512),
    "hudcount": (0, 32),
    "int": (-(2**31), 2**31 - 1),
}
ENUM = {
    "scope": ["all", "models", "marked"],
    "curve": ["linear", "smooth", "cut", "spline"],
    "mode2": ["platform", "topdown"],
    "tileKind": ["solid", "platform", "hazard", "decor"],
    "raymode": ["d3d11", "compute", "dxr", "auto"],
    "kind": KINDS,
    "geo": GEO,
    "body": ["none", "static", "rigid"],
    "style": ["pbr", "stone", "sea", "leaf", "toon"],
}
VECTORS = {"v4": 4, "v5": 5, "v2": 2, "v3": 3, "size": 3, "tx": 9}


class Invalid(ValueError):
    pass


def require(ok, msg):
    if not ok:
        raise Invalid(msg)


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    ).hexdigest()


def fields(desc):
    return {key.rstrip("?"): kind for key, kind in (pair.split(":") for pair in desc.split())}


def schema():
    def ref(k):
        return {"$ref": "#/$defs/" + k}

    def obj(desc, req):
        return {
            "type": "object",
            "properties": {k: ref(v) for k, v in fields(desc).items()},
            "required": req,
            "additionalProperties": False,
        }

    defs = {k: obj(v, REQUIRED.get(k, "").split()) for k, v in TYPES.items()}
    for k, m in MAPS.items():
        defs[k] = {"type": "object", "additionalProperties": ref(m)}
        if k != "checks":
            defs[k]["propertyNames"] = {"pattern": ID}
    for k, (t, a, b) in LISTS.items():
        defs[k] = {"type": "array", "items": ref(t), "minItems": a, "maxItems": b}
    for k, e in ENUM.items():
        defs[k] = {"enum": e}
    for k, n in VECTORS.items():
        defs[k] = {
            "type": "array",
            "minItems": n,
            "maxItems": n,
            "items": ref("pos" if k == "size" else "num"),
        }
    for k, (a, b) in LIMITS.items():
        defs[k] = {"type": "integer", "minimum": a, "maximum": b}
    for key, table in [("op", OPS), ("action", ACTIONS)]:
        variants = []
        for op, desc in table.items():
            rule = obj(desc, ["op"] + [s.split(":")[0] for s in desc.split() if "?" not in s])
            rule["properties"]["op"] = {"const": op}
            variants.append(rule)
        defs[key] = {"oneOf": variants}
    defs.update(
        version={"const": 1},
        id={"type": "string", "pattern": ID},
        str={"type": "string"},
        bool={"type": "boolean"},
        color={"type": "string", "pattern": "^#[a-fA-F0-9]{6}([a-fA-F0-9]{2})?$"},
        scalar={"type": ["string", "number", "boolean"]},
        num={"type": "number"},
        pos={"type": "number", "exclusiveMinimum": 0},
        nonneg={"type": "number", "minimum": 0},
        unit={"type": "number", "minimum": 0, "maximum": 1},
        fov={"type": "number", "minimum": 1, "maximum": 175},
        test={"anyOf": [ref("scalar"), {"type": "null"}, obj("near:num tolerance:nonneg", ["near"])]},
    )
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$ref": "#/$defs/project",
        "$defs": defs,
    }


def check(x, t="project", p="$"):
    def need(cond, expected=t):
        require(cond, f"{p} expected {expected}")

    if t in TYPES or t in ("op", "action"):
        need(isinstance(x, dict))
        if t in TYPES:
            desc = TYPES[t]
            keys = REQUIRED.get(t, "").split()
        else:
            table = OPS if t == "op" else ACTIONS
            need(isinstance(x.get("op"), str) and x["op"] in table, "known " + t)
            desc = "op:id " + table[x["op"]]
            keys = [s.split(":")[0] for s in desc.split() if "?" not in s]
        allowed = fields(desc)
        for k in keys:
            require(k in x, f"{p} missing {k}")
        for k, v in x.items():
            require(k in allowed, f"{p} unknown field {k}")
            check(v, allowed[k], p + "." + k)
    elif t in MAPS:
        need(isinstance(x, dict))
        for k, v in x.items():
            if t != "checks":
                check(k, "id", p + " key " + k)
            check(v, MAPS[t], p + "." + k)
    elif t in LISTS or t in VECTORS:
        if t in VECTORS:
            typ, a, b = ("pos" if t == "size" else "num"), VECTORS[t], VECTORS[t]
        else:
            typ, a, b = LISTS[t]
        need(isinstance(x, list) and a <= len(x) <= b)
        for i, v in enumerate(x):
            check(v, typ, p + f"[{i}]")
    elif t in ENUM:
        need(x in ENUM[t], str(ENUM[t]))
    elif t in LIMITS:
        a, b = LIMITS[t]
        need(type(x) is int and a <= x <= b, f"integer {a}..{b}")
    elif t == "test":
        if x is None:
            return
        if isinstance(x, dict):
            need("near" in x and not set(x) - {"near", "tolerance"})
            check(x["near"], "num", p)
            check(x.get("tolerance", 0), "nonneg", p)
        else:
            check(x, "scalar", p)
    elif t == "version":
        need(type(x) is int and x == 1)
    elif t == "scalar":
        if not isinstance(x, (bool, str)):
            check(x, "num", p)
    elif t == "bool":
        need(type(x) is bool)
    elif t == "str":
        need(isinstance(x, str))
    elif t == "id":
        need(isinstance(x, str) and re.fullmatch(ID, x))
    elif t == "color":
        need(isinstance(x, str) and re.fullmatch(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", x))
    else:
        need(type(x) in (int, float) and math.isfinite(x) and abs(x) < 1e15)
        if t == "pos":
            need(x > 0)
        elif t == "nonneg":
            need(x >= 0)
        elif t == "unit":
            need(0 <= x <= 1)
        elif t == "fov":
            need(1 <= x <= 175)
        else:
            need(t == "num")


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect_asset(path):
    ext = path.suffix.lower()
    info = {"bytes": path.stat().st_size, "sha256": file_hash(path)}
    require(info["bytes"] > 0, f"Empty asset {path.name}")
    with path.open("rb") as f:
        header = f.read(16)
        if ext == ".hvg":
            require(header[:4] == b"HVG1", "Invalid geometry")
            length = struct.unpack_from("<I", header, 4)[0]
            require(0 < length <= 32 * 1024 * 1024, "Invalid geometry index")
            f.seek(8)
            doc = json.loads(f.read(length))
            info.update(pages=len(doc["nodes"]), triangles=doc["triangles"])
        elif ext == ".glb":
            require(
                len(header) >= 12 and struct.unpack("<4sII", header[:12]) == (b"glTF", 2, info["bytes"]),
                f"Invalid GLB {path.name}",
            )
            f.seek(12)
            size, typ = struct.unpack("<I4s", f.read(8))
            require(typ == b"JSON" and size <= info["bytes"] - 20, "Missing glTF metadata")
            meta = json.loads(f.read(size))
            for obj in meta.get("buffers", []) + meta.get("images", []):
                require("uri" not in obj, "GLB must contain its buffers and textures")
            info.update(
                meshes=len(meta.get("meshes", [])),
                morphCounts=[
                    len(meta["meshes"][node["mesh"]]["primitives"][0].get("targets", []))
                    if "mesh" in node
                    else 0
                    for node in meta.get("nodes", [])
                ],
                animations=[
                    a.get("name", f"Animation{i}") for i, a in enumerate(meta.get("animations", []))
                ],
            )
        elif ext == ".wav":
            with wave.open(str(path), "rb") as wav:
                require(
                    wav.getsampwidth() == 2
                    and wav.getnchannels() in (1, 2)
                    and wav.getnframes() > 0
                    and wav.getcomptype() == "NONE",
                    "Expected PCM16 mono/stereo WAV",
                )
                info.update(rate=wav.getframerate(), channels=wav.getnchannels())
        else:
            require(
                header.startswith(b"\x89PNG" if ext == ".png" else b"\xff\xd8"),
                f"Invalid image {path.name}",
            )
    return info


def compile_project(root, raw):
    check(raw)
    game = copy.deepcopy(raw)
    for k in "assets hud materials prefabs cells rules state".split():
        game.setdefault(k, {})
    refs = {}
    for name, rel in game["assets"].items():
        path = (root / rel).resolve()
        require(
            rel.startswith("assets/")
            and ".." not in rel.split("/")
            and "\\" not in rel
            and ":" not in rel
            and path.is_relative_to(root.resolve())
            and path.is_file(),
            f"Invalid asset {rel}",
        )
        require(
            any(path.suffix in arr for arr in FORMATS.values()),
            f"Use a supported lowercase filename extension for {rel}",
        )
        refs[name] = inspect_asset(path)

    def asset(key, kind):
        require(
            key in refs and Path(game["assets"][key]).suffix.lower() in FORMATS[kind],
            f"{key} must be a valid {kind} asset",
        )

    def validate_shape(d, label):
        require(d["kind"] not in ("water", "terrain") or "size" in d, label + " needs size")
        if d["kind"] == "ring" and "size" in d:
            require(
                d["size"][0] > d["size"][1] * 2, label + " ring diameter must exceed twice its thickness"
            )

    for m in game["materials"].values():
        for prop in ("texture", "normal", "orm"):
            if prop in m:
                asset(m[prop], "image")
    for key in game.get("bindings", {}):
        require(
            len(key) == 1 and key in "BCFGHIJKLMNOQTUVXYZ",
            "Use one unreserved uppercase key such as F or Q",
        )
    world = game["world"]
    require(
        world.get("height", 1.78) > 2 * world.get("radius", 0.34), "Character height must exceed diameter"
    )
    require(world.get("far", 750) > 0.06, "Camera far plane too small")
    if "environment" in world:
        asset(world["environment"], "image")
    if "landscape" in game:
        require(
            {"loam", "basalt", "reed", "cedar"} <= game["materials"].keys(), "Landscape materials missing"
        )
    require(8 <= world.get("tile", 128) <= 8192, "Tile width outside 8..8192")
    points = game.get("navigation", {})
    for name, point in points.items():
        for dest in point["links"]:
            require(dest in points and name != dest, "Bad link " + name + " to " + dest)
    sun = game["world"].get("sun", [0, 1, 0])
    require(any(sun), "world.sun cannot be zero")

    def expand(e, label, stack=(), level=0):
        require(level < 32, label + " nesting exceeds 32")
        if "prefab" in e:
            name = e["prefab"]
            require(
                name in game["prefabs"] and name not in stack, label + " missing or circular prefab " + name
            )
            base = dict(game["prefabs"][name])
            base.update({k: v for k, v in e.items() if k != "prefab"})
            return expand(base, label, stack + (name,), level + 1)
        require("kind" in e, label + " missing kind")
        d = e.copy()
        kind = d["kind"]
        body = d.get("body", "none")
        if "mat" in d:
            require(d["mat"] in game["materials"], label + " unknown material " + d["mat"])
        if d.get("ccd"):
            require(
                body == "rigid" and kind == "ball" and "hitbox" not in d,
                label + " ccd requires a rigid sphere",
            )
        if body != "none":
            require(
                kind in ["box", "ball", "column", "terrain", "ring", "model", "marker", "virtual"],
                label + " unsupported collider kind",
            )
            require(
                "scale" not in d and "motion" not in d,
                label + " use size instead of scale, physics bodies cannot have motion",
            )
            if kind in ("model", "marker", "ring", "virtual"):
                require("hitbox" in d, label + " requires hitbox")
            if kind == "terrain":
                require(
                    body == "static" and not any(d.get("rot", [0, 0, 0])),
                    label + " heightfields must be static and axis aligned",
                )
            if kind == "column":
                require("hitbox" in d, label + " column needs explicit box hitbox")
        if kind == "virtual":
            asset(d.get("asset"), "virtual")
        if kind in ("model", "sound"):
            asset(d.get("asset"), "audio" if kind == "sound" else "model")
        if "friction" in d or "restitution" in d:
            require(body != "none", label + " contact parameters need a body")
        if any(k in d for k in ("velocity", "angular", "drag", "mass")):
            require(body == "rigid", label + " dynamics need rigid")
        if "motionSet" in d:
            require(
                kind == "model"
                and body == "none"
                and not any(k in d for k in ("animator", "motion", "paged")),
                "motionSet needs an independent model without body or animator",
            )
            cfg = d["motionSet"]
            model = refs[d["asset"]]
            require(set(cfg["clips"]) <= set(model["animations"]), "Missing motion clip")
            require(max([cfg["root"], *cfg["joints"]]) < len(model["morphCounts"]), "Invalid motion joint")
        if "blendSpace" in d:
            require("motionSet" in d, label + " needs motionSet for root extraction")
            space = d["blendSpace"]
            samples = space["points"]
            require(
                all(s["clip"] in refs[d["asset"]]["animations"] for s in samples),
                label + " unknown blend clip",
            )
            require(
                len(set(tuple(s["at"]) for s in samples)) == len(samples), label + " duplicate blend point"
            )
            used = set()
            for indices in space["faces"]:
                require(max(indices) < len(samples), label + " invalid blend face")
                used.update(indices)
                (x, y), (u, v), (a, b) = [samples[i]["at"] for i in indices]
                require(abs((u - x) * (b - y) - (v - y) * (a - x)) > 1e-9, label + " degenerate blend face")
            require(len(used) == len(samples), label + " unreferenced blend point")
            phases = [m["phase"] for m in space.get("markers", [])]
            require(
                phases == sorted(phases) and all(p < 1 for p in phases),
                label + " markers must be ordered in [0,1)",
            )
        for transition in d.get("animator", []):
            require(
                kind == "model" and transition["clip"] in refs[d["asset"]]["animations"],
                "Missing animator clip",
            )
        if "clip" in d:
            require(
                kind == "model" and d["clip"] in refs[d["asset"]]["animations"],
                label + " unknown model clip",
            )
        if kind == "batch":
            require("mesh" in d, label + " missing mesh")
            validate_shape(d["mesh"], label + ".mesh")
            require("count" not in d or "instances" not in d, label + " choose count or instances")
            a, b = d.get("scales", [0.7, 1.3])
            require(0 < a <= b, label + " invalid scale range")
            for tx in d.get("instances", []):
                require(min(tx[6:]) > 0, label + " nonpositive instance scale")
        if "prompt" in d:
            require("radius" in d, label + " prompt needs radius")
        if "far" in d:
            require(d["far"] > d.get("near", 0), label + " invalid LOD range")
        validate_shape(d, label)
        if "parts" in d:
            d["parts"] = [expand(part, label + ".parts", stack, level + 1) for part in d["parts"]]
            if "motion" in d or "scale" in d or body != "none":

                def collides(piece):
                    return piece.get("body", "none") != "none" or any(
                        collides(c) for c in piece.get("parts", [])
                    )

                require(
                    not any(collides(c) for c in d["parts"]),
                    label + " cannot move, scale or nest a child collider",
                )
        if level and ("motion" in d or "radius" in d or body == "rigid") and ".parts" in label:
            raise Invalid(label + " motion, sensors and rigid bodies require a named entity")
        return d

    for name in game["prefabs"]:
        expand({"prefab": name}, name)
    names = {}
    for table in [game["entities"]] + [c["entities"] for c in game["cells"].values()]:
        for name, d in table.items():
            require(name not in names, "Duplicate entity " + name)
            names[name] = table[name] = expand(d, name)

    def static(e):
        return (
            e.get("body") != "rigid"
            and not any(k in e for k in ("radius", "motion", "clip"))
            and e.get("kind") != "sound"
            and all(static(child) for child in e.get("parts", []))
        )

    for name, e in names.items():
        if "landscape" in game:
            require(
                not re.fullmatch(r"(ridge|cedar|reed|basalt|canopy)_-?\d+_-?\d+", name),
                "Reserved landscape id",
            )
        if e.get("paged"):
            require(
                static(e) and name in game["entities"], name + " paging requires a static top-level entity"
            )
    from authoring import validate_media

    validate_media(root, game, refs)
    for key in game["hud"].get("targets", []):
        require(key in names and not names[key].get("paged"), "Compass target must be resident " + key)
    for key, r in game["rules"].items():
        if r["on"] in ("enter", "exit", "use"):
            target = names.get(r.get("target"), {})
            require("radius" in target, key + " needs a target with radius")
            if r["on"] == "use":
                require("prompt" in target, key + " needs a target with prompt")
        if r["on"] == "contact":
            require(r.get("target") in names, key + " missing contact target")
        if r["on"] == "arrive":
            require(r.get("target") in names, key + " missing arrival target")
        for a in r["actions"]:
            if a["op"] == "sequence" and a.get("name"):
                seq = game.get("sequences", {}).get(a["name"])
                require(seq and a.get("time", 0) <= seq["length"], "Missing sequence or invalid time")
            if a["op"] == "launch2d":
                require(game.get("plane", {}).get("mode") == "platform" and abs(a["speed"]) <= 40,
                        "launch2d needs a platform map and a vertical speed within +/-40")
            if a["op"] == "tile2d":
                plane = game.get("plane", {})
                rows = plane.get("map", [])
                require(
                    0 <= a["row"] < len(rows)
                    and 0 <= a["col"] < len(rows[0])
                    and (a["tile"] == "." or a["tile"] in plane["tiles"]),
                    "Invalid tile edit",
                )
            if a["op"] == "actor2d":
                require(a["actor"] in game.get("plane", {}).get("actors", {}), "Missing 2D actor")
                require("sprite" not in a or a["sprite"] in game["plane"]["sprites"], "Missing sprite")
            if "target" in a and a["op"] != "ik":
                require(a["target"] in names, key + " missing camera focus")
            if "to" in a:
                require(a["to"] in points, key + " missing waypoint")
            if "id" in a:
                require(a["id"] in names, key + " missing target " + a["id"])
            if "asset" in a:
                asset(a["asset"], "audio")
            if a["op"] in ("impulse", "velocity"):
                require(names[a["id"]].get("body") == "rigid", key + " expects a rigid body")
            if a["op"] in ("ik", "layer", "morph"):
                require(names[a["id"]]["kind"] == "model", "Rig action requires a model")
            if a["op"] == "blend":
                require("blendSpace" in names[a["id"]], "Missing blendSpace")
            if a["op"] == "match":
                require("motionSet" in names[a["id"]], "Missing motionSet")
            if a["op"] == "morph":
                counts = refs[names[a["id"]]["asset"]]["morphCounts"]
                require(a["node"] < len(counts) and a["index"] < counts[a["node"]], "Missing morph target")
            if a["op"] in ("clip", "layer") and "clip" in a:
                model = names[a["id"]]
                require(
                    model["kind"] == "model" and a["clip"] in refs[model["asset"]]["animations"],
                    key + " missing clip",
                )
    for rule in game["rules"].values():
        for a in rule["actions"]:
            require(
                not any(
                    names.get(a.get(k), {}).get("paged") if isinstance(a.get(k), str) else False
                    for k in ("id", "target")
                ),
                "Keep gameplay targets resident",
            )
    if world.get("afterglow"):
        required = {"hero", "caseBox", "caseLine", "caseLight"}
        required.update(f"ped{i}" for i in range(22))
        for i in range(25):
            required.add(f"car{i}")
            required.update(f"car{i}w{k}" for k in range(4))
        for side in (-1, 1):
            required.update((f"beacon{side}", f"flash{side}"))
            for i in (0, 24):
                required.update((f"car{i}head{side}", f"car{i}tail{side}"))
        require(required <= set(game["entities"]), "Afterglow needs the complete street and vehicle kit")
        hero = refs.get(names["hero"].get("asset"), {})
        require(
            {"Idle", "Walk", "Run", "Jump", "Reach", "Sneak"} <= set(hero.get("animations", [])),
            "Afterglow needs all six actor clips",
        )
        for cue in ("motor", "air", "skid", "siren", "rain", "radio", "chime", "end", "step", "clutch", "thud"):
            asset(cue, "audio")
    game.pop("prefabs")
    game["revision"] = digest([raw, refs])
    return game, refs
