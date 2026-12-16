"""Ordered snapshots with one shared world block and fixed-width per-player data."""

import json
import struct
import zlib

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


def body_snapshot(packet, precision):
    """Round the wire copy only. World persistence and host replay share the original."""
    if precision is None:
        return packet
    world = packet["world"]

    def quantize(values):
        result = []
        for value in values:
            n = round(value, precision)
            result.append(int(n) if n == int(n) else n)
        return result

    vectors = {"at", "angular", "linear", "orientation", "rot"}
    bodies = {
        uid: {k: quantize(v) if k in vectors else v for k, v in body.items()}
        for uid, body in world["bodies"].items()
    }
    return {**packet, "world": {**world, "bodies": bodies}}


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


class Roster:
    """Consume the private host frame once. Never return the spawn/region block to clients."""

    def __init__(self, data, raw, count, persistent, filtered, subscribers=None):
        self.labels = data.pop("labels")
        self.regions = data.pop("regions")
        end = count * PLAYER.size
        offset = end + (12 * count if persistent else 0)
        require(offset <= len(raw), "Truncated host roster")
        self.blocks = [raw[n : n + PLAYER.size] for n in range(0, end, PLAYER.size)]
        self.ids = [b[:12].hex() for b in self.blocks]
        self.index = {uid: n for n, uid in enumerate(self.ids)}
        require(len(self.index) == count, "Duplicate player key")
        self.spawns = raw[end:offset]
        self.full = tuple(range(count))
        self.visible = {}
        self.worlds = {}
        self.records = {}
        self.cache = {}
        for uid in self.ids:
            wanted = subscribers is None or uid in subscribers
            indices = self.full
            if filtered:
                length = struct.unpack_from("<H", raw, offset)[0]
                offset += 2
                if length:
                    require(length <= count, "Invalid visibility length")
                    if wanted:
                        indices = struct.unpack_from(f"<{length}H", raw, offset)
                    offset += length * 2
            if wanted:
                self.visible[uid] = indices
        require(offset == len(raw), "Unexpected host trailer")

    def player(self, i):
        if i not in self.records:
            row = PLAYER.unpack(self.blocks[i])
            self.records[i] = dict(
                ack=row[1],
                at=list(row[2:5]),
                look=list(row[5:7]),
                velocity=list(row[7:10]),
                grounded=bool(row[10]),
                prompt=self.labels[row[11]],
            )
        return self.records[i]

    def checkpoint(self, uid):
        i = self.index[uid]
        return dict(
            self.player(i),
            inside=self.regions.get(uid, {}),
            spawn=list(struct.unpack_from("<3f", self.spawns, 12 * i)),
        )

    def players(self, indices):
        return {self.ids[i]: self.player(i) for i in indices}

    def encode(self, data, indices, delta):
        basis = data["base"] if delta else None
        key = (indices, basis)
        if key in self.cache:
            return self.cache[key]
        if basis not in self.worlds:
            world = {k: v for k, v in data.items() if k != "players"}
            world["prompts"] = self.labels
            self.worlds[basis] = zlib.compress(
                json.dumps(world, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(), 1
            )
        common = self.worlds[basis]
        full = indices is self.full and len(indices) >= 24
        roster = (
            b"".join(self.blocks)
            if indices is self.full
            else b"".join(map(self.blocks.__getitem__, indices))
        )
        if full:
            roster = zlib.compress(roster, 1)
        packet = HEADER.pack(b"HNP2", len(common), len(indices), int(full)) + common + roster
        self.cache[key] = packet
        return packet
