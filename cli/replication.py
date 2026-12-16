"""Ordered snapshots with one shared world block and fixed-width per-player data."""

import json
import math
import struct
import zlib
from collections import defaultdict

from spec import require

PROTOCOL = "haeon.grid.v2"
HEADER = struct.Struct("<4sIHH")
PLAYER = struct.Struct("<12sI8fBH")
LIMIT = 512


def inflate(data, cap):
    d = zlib.decompressobj()
    out = d.decompress(data, cap)
    require(d.eof and not d.unused_data, "Invalid compressed block")
    return out


def split(raw):
    magic, length, count, flags = HEADER.unpack_from(raw)
    require(
        magic == b"HNP2" and 1 <= count <= LIMIT and flags <= 1 and HEADER.size + length < len(raw),
        "Invalid grid packet",
    )
    end = HEADER.size + length
    players = raw[end:]
    if flags:
        players = inflate(players, count * PLAYER.size)
    require(len(players) == count * PLAYER.size, "Invalid player count")
    return raw[HEADER.size : end], players


def decode(raw):
    world, players = split(raw)
    doc = json.loads(inflate(world, 8388608))
    labels = doc.pop("prompts")
    doc["players"] = {
        row[0].hex(): dict(
            ack=row[1],
            at=list(row[2:5]),
            look=list(row[5:7]),
            velocity=list(row[7:10]),
            grounded=bool(row[10]),
            prompt=labels[row[11]],
        )
        for row in PLAYER.iter_unpack(players)
    }
    return doc


class Visibility:
    """The horizontal grid only finds candidates. Final inclusion is an exact 3D radius."""

    def __init__(self, peers, radius):
        self.all = tuple(peers)
        self.positions = {k: p["at"] for k, p in peers.items()}
        self.radius = radius
        self.cells = defaultdict(list)
        self.cache = {}
        if radius:
            for k, point in self.positions.items():
                self.cells[self.at(point)].append(k)

    def at(self, p):
        return math.floor(p[0] / self.radius), math.floor(p[2] / self.radius)

    def visible(self, k):
        if not self.radius:
            return self.all
        pos = self.positions[k]
        cell = self.at(pos)
        if cell not in self.cache:
            x, z = cell
            self.cache[cell] = [
                uid
                for i in range(x - 1, x + 2)
                for j in range(z - 1, z + 2)
                for uid in self.cells.get((i, j), ())
            ]
        return tuple(uid for uid in self.cache[cell] if math.dist(pos, self.positions[uid]) <= self.radius)


class GridEncoder:
    def __init__(self, peers):
        self.blocks = {}
        self.prompts = {}
        self.worlds = {}
        for uid, p in peers.items():
            prompt = self.prompts.setdefault(p["prompt"], len(self.prompts))
            self.blocks[uid] = PLAYER.pack(
                bytes.fromhex(uid), p["ack"], *p["at"], *p["look"], *p["velocity"], p["grounded"], prompt
            )

    def encode(self, data, ids, delta):
        if delta not in self.worlds:
            world = {k: v for k, v in data.items() if k != "players"}
            world["prompts"] = list(self.prompts)
            self.worlds[delta] = zlib.compress(
                json.dumps(world, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(), 1
            )
        common = self.worlds[delta]
        full = len(ids) == len(self.blocks) and len(ids) >= 24
        roster = b"".join(map(self.blocks.__getitem__, ids))
        if full:
            roster = zlib.compress(roster, 1)
        return HEADER.pack(b"HNP2", len(common), len(ids), int(full)) + common + roster
