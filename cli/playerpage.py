"""Versioned active-player snapshots. The public visibility lists are never stored."""

import base64
import json

from replication import LIMIT, PLAYER, Roster
from spec import require


class PlayerPage:
    """Retain the host's lossless roster and spawn data until the next committed tick."""

    def __init__(self, roster, links, tracked):
        self.roster = roster
        self.links = links
        self.tracked = tracked

    def checkpoint(self, uid):
        return dict(self.roster.checkpoint(uid), _link=self.links[uid])

    def encode(self):
        roster = self.roster
        private = b"".join(roster.blocks) + roster.spawns
        require(len(private) == len(roster.ids) * (PLAYER.size + 12), "Missing private roster block")
        return json.dumps(
            [
                1,
                base64.b64encode(private).decode("ascii"),
                roster.labels,
                roster.regions,
                [self.links[k] for k in roster.ids],
                [int(k in self.tracked) for k in roster.ids],
            ],
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )

    @classmethod
    def decode(cls, text):
        version, packed, labels, regions, links, flags = json.loads(text)
        n = len(links)
        require(
            version == 1 and n <= LIMIT and len(flags) == n and all(x in (0, 1) for x in flags),
            "Unsupported player page",
        )
        require(len(packed) <= 4 * ((n * (PLAYER.size + 12) + 2) // 3), "Oversized player page")
        data = base64.b64decode(packed, validate=True)
        roster = Roster(dict(labels=labels, regions=regions), data, n, True, False)
        return cls(
            roster,
            dict(zip(roster.ids, links, strict=True)),
            {k for k, permanent in zip(roster.ids, flags, strict=True) if permanent},
        )


def has_pages(db, schema):
    return bool(
        db.execute(f"SELECT 1 FROM {schema}.sqlite_master WHERE type='table' AND name='pages'").fetchone()
    )


def read_pages(db, schema):
    if not has_pages(db, schema):
        return {}
    pages = {}
    for shard, frame, body, world_frame in db.execute(f"""
            SELECT a.shard,a.frame,a.body,w.frame FROM {schema}.pages a
            LEFT JOIN {schema}.worlds w ON w.shard=a.shard"""):
        require(frame == world_frame, "Roster and world frame disagree")
        pages[shard] = PlayerPage.decode(body)
    for shard, uid in db.execute(f"SELECT shard,uid FROM {schema}.peers WHERE state IS NULL"):
        require(shard in pages and uid in pages[shard].tracked, "Missing active profile")
    return pages


def flatten(db, schema):
    """Turn references into normal rows. A transfer may already own a newer state."""
    pages = read_pages(db, schema)
    for shard, page in pages.items():
        permanent = []
        guests = []
        for uid in page.roster.ids:
            state = json.dumps(page.checkpoint(uid), separators=(",", ":"), allow_nan=False)
            if uid in page.tracked:
                permanent.append((state, shard, uid))
            else:
                guests.append((shard, uid, state))
        db.executemany(
            f"UPDATE {schema}.peers SET state=? WHERE shard=? AND uid=? AND state IS NULL", permanent
        )
        db.execute(f"DELETE FROM {schema}.live WHERE shard=?", (shard,))
        db.executemany(f"INSERT INTO {schema}.live VALUES (?,?,?)", guests)
        db.execute(f"DELETE FROM {schema}.pages WHERE shard=?", (shard,))


def write_page(db, schema, shard, frame, body, entered, left):
    # NULL means the latest checkpoint lives in the shard page. Only membership
    # changes write per-profile rows. A transferred row can never be reinserted
    # by a stale departure from its old world.
    if left:
        db.executemany(f"UPDATE {schema}.peers SET state=? WHERE shard=? AND uid=? AND state IS NULL", left)
    if entered:
        db.executemany(
            f"""INSERT INTO {schema}.peers VALUES (?,?,NULL)
                    ON CONFLICT(shard,uid) DO UPDATE SET state=NULL""",
            ((shard, k) for k in entered),
        )
    db.execute(f"DELETE FROM {schema}.live WHERE shard=?", (shard,))
    if body is None:
        db.execute(f"DELETE FROM {schema}.pages WHERE shard=?", (shard,))
    else:
        db.execute(
            f"""INSERT INTO {schema}.pages VALUES (?,?,?) ON CONFLICT(shard)
                      DO UPDATE SET frame=excluded.frame,body=excluded.body""",
            (shard, frame, body),
        )
