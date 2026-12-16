"""One independent world per shard, committed together with its active players."""

import asyncio
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from spec import require


class Store:
    def __init__(self, path, revision, shards, durability="periodic", roaming=False):
        self.write_lock = asyncio.Lock()
        self.path = Path(path).resolve()
        self.path.parent.mkdir(exist_ok=True, parents=True)
        # A separate SQLite file holds a process-scoped lease. No stale lock on process exit.
        self.lease = sqlite3.connect(str(self.path) + ".writer", timeout=0)
        self.lease.execute("BEGIN EXCLUSIVE")
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        mode = self.db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        require(mode.lower() == "wal", "Storage requires SQLite write-ahead logging")
        self.db.execute("PRAGMA synchronous=NORMAL" if durability == "wal" else "PRAGMA synchronous=FULL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS meta(id INTEGER PRIMARY KEY, revision TEXT, shards INTEGER);
        CREATE TABLE IF NOT EXISTS worlds(shard INTEGER PRIMARY KEY, frame INTEGER, stamp INTEGER, state TEXT);
        CREATE TABLE IF NOT EXISTS peers(shard INTEGER, uid TEXT, state TEXT, PRIMARY KEY(shard,uid));
        """)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO meta VALUES (1,?,?)", (revision, shards))
            require(
                self.db.execute("SELECT revision,shards FROM meta WHERE id=1").fetchone()
                == (revision, shards),
                "Store requires matching game revision and shard count",
            )
        existing = self.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='transfers'"
        ).fetchone()
        if roaming and not existing:
            require(
                not self.db.execute("SELECT 1 FROM peers LIMIT 1").fetchone()
                and not self.db.execute("SELECT 1 FROM worlds LIMIT 1").fetchone(),
                "Roaming requires a new store, or an existing roaming store",
            )
            self.db.executescript("""
                BEGIN;
                CREATE UNIQUE INDEX one_location ON peers(uid);
                CREATE TABLE transfers(request TEXT PRIMARY KEY, uid TEXT NOT NULL, signature TEXT NOT NULL,
                                       result TEXT NOT NULL, stamp INTEGER NOT NULL);
                COMMIT;
            """)
        require(not existing or roaming, "Reopen this database with --roaming")
        self.reader = sqlite3.connect(self.path)
        # Keep ordinary WAL checkpoints off the snapshot delivery path. A larger
        # automatic checkpoint remains as a fallback if housekeeping falls behind.
        self.maintenance = None
        if durability == "wal":
            self.db.execute("PRAGMA wal_autocheckpoint=16384")
            self.maintenance = sqlite3.connect(self.path, check_same_thread=False, timeout=0)
            self.maintenance.execute("PRAGMA synchronous=NORMAL")

    async def checkpoint(self):
        if self.maintenance is not None:

            def run():
                self.maintenance.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()

            await asyncio.to_thread(run)

    def world(self, shard):
        row = self.reader.execute("SELECT state FROM worlds WHERE shard=?", (shard,)).fetchone()
        return row[0] if row else None

    def peer(self, shard, uid):
        row = self.reader.execute(
            "SELECT state FROM peers WHERE shard=? AND uid=?", (shard, uid)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def location(self, uid):
        row = self.reader.execute("SELECT shard FROM peers WHERE uid=?", (uid,)).fetchone()
        return row[0] if row else None

    def receipt(self, request, signature):
        row = self.reader.execute(
            "SELECT signature,result FROM transfers WHERE request=?", (request,)
        ).fetchone()
        if row:
            require(row[0] == signature, "Transfer request ID already used for different parameters")
            return {**json.loads(row[1]), "replayed": True}

    def transfer(self, states, result, signature):
        # The unique uid and receipt live in the same transaction. Before commit a
        # retry still sees the source, after commit it sees the original receipt.
        with self.db:
            changed = self.db.executemany(
                "UPDATE peers SET shard=?, state=? WHERE uid=? AND shard=?",
                (
                    (result["to"], json.dumps(state, allow_nan=False), uid, result["source"])
                    for uid, state in states.items()
                ),
            )
            require(changed.rowcount == len(states), "Source profile changed during transfer")
            self.db.execute(
                "INSERT INTO transfers VALUES (?,?,?,?,strftime('%s','now'))",
                (result["request"], result["id"], signature, json.dumps(result, allow_nan=False)),
            )

    async def save(self, records):
        async with self.write_lock:
            await asyncio.to_thread(self.commit, records)

    def commit(self, records):
        def encode(data):
            return json.dumps(data, separators=(",", ":"), allow_nan=False)

        with self.db:
            for shard, world, players in records:
                self.db.execute(
                    "INSERT OR REPLACE INTO worlds VALUES (?,?,strftime('%s','now'),?)",
                    (shard, world["frame"], encode(world)),
                )
                self.db.executemany(
                    "INSERT INTO peers VALUES (?,?,?) ON CONFLICT(shard,uid) DO UPDATE SET state=excluded.state",
                    ((shard, k, encode(v)) for k, v in players.items()),
                )

    def close(self):
        if self.maintenance is not None:
            self.maintenance.close()
        self.reader.close()
        self.db.close()
        self.lease.close()


def inspect_store(path, backup):
    file = Path(path).resolve()
    require(file.is_file(), "Store does not exist")
    with closing(sqlite3.connect(file.as_uri() + "?mode=ro", uri=True)) as db:
        require(db.execute("PRAGMA quick_check").fetchone() == ("ok",), "Invalid SQLite database")
        revision, shards = db.execute("SELECT revision,shards FROM meta WHERE id=1").fetchone()
        records = [
            dict(shard=i, frame=f, unix=t, players=n)
            for i, f, t, n in db.execute(
                "SELECT shard,frame,stamp,(SELECT count(*) FROM peers p WHERE p.shard=w.shard) FROM worlds w ORDER BY shard"
            )
        ]
        if backup:
            dest = Path(backup).resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.touch(exist_ok=False)
            with closing(sqlite3.connect(dest)) as copy:
                db.backup(copy)
                require(copy.execute("PRAGMA quick_check").fetchone() == ("ok",), "Invalid backup")
        roaming = bool(
            db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='transfers'").fetchone()
        )
        return dict(
            revision=revision,
            shards=shards,
            worlds=records,
            backup=backup,
            roaming=roaming,
            transfers=db.execute("SELECT count(*) FROM transfers").fetchone()[0] if roaming else 0,
            profiles_by_shard=[
                (db.execute("SELECT count(*) FROM peers WHERE shard=?", (i,)).fetchone()[0])
                for i in range(shards)
            ],
        )
