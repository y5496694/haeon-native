"""One independent world per shard, committed together with its active players."""

import asyncio
import base64
import hashlib
import json
import math
import sqlite3
import time
import zlib
from collections import deque
from contextlib import ExitStack, closing
from pathlib import Path

from playerpage import PlayerPage, flatten, read_pages, write_page
from replication import inflate
from spec import require


def pair_paths(path, second):
    a, b = Path(path).resolve(), Path(second).resolve()
    x, y = sorted([str(a).casefold(), str(b).casefold()], key=len)
    require(
        x != y
        and y not in (x + ".writer", x + "-wal", x + "-shm", x + "-journal")
        and not (a.exists() and b.exists() and a.samefile(b)),
        "Use two independent database paths",
    )
    return a, b


def fingerprint(db, schema):
    value = hashlib.sha256()
    tables = {r[0] for r in db.execute(f"SELECT name FROM {schema}.sqlite_master WHERE type='table'")}
    require({"meta", "peers", "worlds"} <= tables, "Incomplete game database")
    for table, keys in (
        ("meta", "id"),
        ("worlds", "shard"),
        ("peers", "shard,uid"),
        ("transfers", "request"),
        ("live", "shard,uid"),
        ("heads", "id"),
        ("pages", "shard"),
    ):
        if table in tables:
            value.update(table.encode())
            for row in db.execute(f"SELECT * FROM {schema}.{table} ORDER BY {keys}"):
                value.update(json.dumps(row, separators=(",", ":")).encode())
                value.update(b"\n")
    return value.hexdigest()


def comparison(db):
    # Lock both snapshots in a consistent order before streaming their rows.
    db.execute("BEGIN")
    try:
        db.execute("SELECT * FROM main.meta,twin.meta").fetchall()
        for schema in ("main", "twin"):
            require(
                db.execute(f"PRAGMA {schema}.quick_check").fetchone() == ("ok",),
                "Database integrity failure",
            )
        primary, secondary = fingerprint(db, "main"), fingerprint(db, "twin")
        return dict(equal=primary == secondary, primary=primary, mirror=secondary)
    finally:
        db.rollback()


def tip(parent, body):
    return hashlib.sha256((parent + body).encode()).hexdigest()


def insert_players(db, table, rows, update=False):
    # 192 rows stay under the traditional 999-parameter limit. Batch both
    # replicas to avoid crossing between Python and SQLite per avatar.
    tail = " ON CONFLICT(shard,uid) DO UPDATE SET state=excluded.state" if update else ""
    for start in range(0, len(rows), 192):
        part = rows[start : start + 192]
        marks = ",".join(["(?,?,?)"] * len(part))
        db.execute(f"INSERT INTO {table} VALUES {marks}{tail}", [v for row in part for v in row])


def log_body(record):
    text = json.dumps(record, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    # Keep only the current redo operation. Repeated profile field names,
    # world geometry and JSON punctuation otherwise inflate each WAL frame.
    raw = text.encode()
    if 4096 < len(raw) < 128 * 1024 * 1024:
        return "z1" + base64.b64encode(zlib.compress(raw, 1)).decode("ascii")
    return text


def decode_log(body):
    if body.startswith("z1"):
        return json.loads(inflate(base64.b64decode(body[2:], validate=True), 128 * 1024 * 1024))
    return json.loads(body)


def apply_record(db, schema, record):
    # The redo record contains only bound values. Never execute SQL from a file.
    if "flatten" in record:
        flatten(db, schema)
    elif "transfer" in record:
        rows, receipt = record["transfer"]
        changed = db.executemany(f"UPDATE {schema}.peers SET shard=?,state=? WHERE uid=? AND shard=?", rows)
        require(changed.rowcount == len(rows), "Source profile changed during transfer")
        db.execute(f"INSERT INTO {schema}.transfers VALUES (?,?,?,?,?)", receipt)
    else:
        for frame, saved, live in record["frames"]:
            db.execute(f"INSERT OR REPLACE INTO {schema}.worlds VALUES (?,?,?,?)", frame)
            insert_players(db, f"{schema}.peers", saved, update=True)
            if live is not None:
                db.execute(f"DELETE FROM {schema}.live WHERE shard=?", (frame[0],))
                insert_players(db, f"{schema}.live", live)
        for page in record.get("pages", []):
            write_page(db, schema, *page)


def repair_gap(db):
    # WAL commits are atomic per file. An interrupted attached transaction may
    # leave exactly one committed tip. Repair only its direct parent and verify
    # every logical row inside the repair transaction before accepting it.
    message = "Divergent stores. Inspect with storage --compare"
    require(
        all(
            db.execute(f"SELECT 1 FROM {s}.sqlite_master WHERE name='heads'").fetchone()
            for s in ("main", "twin")
        ),
        message,
    )
    heads = {
        s: db.execute(f"SELECT hash,parent,body FROM {s}.heads WHERE id=1").fetchone()
        for s in ("main", "twin")
    }
    for newer, older in (("main", "twin"), ("twin", "main")):
        if not heads[newer] or not heads[older]:
            continue
        h, parent, body = heads[newer]
        if parent != heads[older][0] or h != tip(parent, body):
            continue
        with db:
            db.execute("BEGIN IMMEDIATE")
            apply_record(db, older, decode_log(body))
            db.execute(f"UPDATE {older}.heads SET hash=?,parent=?,body=? WHERE id=1", heads[newer])
            require(fingerprint(db, "main") == fingerprint(db, "twin"), message)
        return
    require(False, message)


class Store:
    def __init__(
        self,
        path,
        revision,
        shards,
        durability="periodic",
        roaming=False,
        mirror=None,
        profile_format="rows",
    ):
        self.write_lock = asyncio.Lock()
        self.path = Path(path).resolve()
        self.resources = ExitStack()
        self.schemas = ("main", "twin") if mirror else ("main",)
        require(
            profile_format in ("rows", "pages") and (profile_format == "rows" or mirror),
            "Profile pages require --mirror",
        )
        self.paged = profile_format == "pages"
        self.pages = {}
        self.residents = {}
        self.samples = deque(maxlen=300)
        self.group = None
        self.repaired = False
        paths = pair_paths(path, mirror) if mirror else (self.path,)
        try:
            for file in paths:
                file.parent.mkdir(exist_ok=True, parents=True)
                conn = self.connect(str(file) + ".writer", timeout=0)
                conn.execute("BEGIN EXCLUSIVE")
            if mirror and self.path.exists() != paths[1].exists():
                source, dest = (self.path, paths[1]) if self.path.exists() else (paths[1], self.path)
                with closing(sqlite3.connect(source)) as db:
                    require(db.execute("PRAGMA quick_check").fetchone() == ("ok",), "Invalid source store")
                    fingerprint(db, "main")
                    dest.touch(exist_ok=False)
                    with closing(sqlite3.connect(dest)) as twin:
                        db.backup(twin)
            self.db = self.connect(self.path, check_same_thread=False)
            if mirror:
                self.db.execute("ATTACH DATABASE ? AS twin", (str(paths[1]),))
                ready = all(
                    self.db.execute(
                        f"SELECT 1 FROM {s}.sqlite_master WHERE type='table' AND name='heads'"
                    ).fetchone()
                    for s in self.schemas
                )
                for schema in () if ready and durability == "wal" else self.schemas:
                    mode = self.db.execute(f"PRAGMA {schema}.journal_mode=DELETE").fetchone()[0]
                    require(mode.lower() == "delete", "Rollback journal required for atomic mirroring")
                    self.db.execute(f"PRAGMA {schema}.synchronous=FULL")
                if any(
                    self.db.execute(f"SELECT 1 FROM {k}.sqlite_master LIMIT 1").fetchone()
                    for k in self.schemas
                ):
                    if not comparison(self.db)["equal"]:
                        repair_gap(self.db)
                        self.repaired = True
            else:
                mode = self.db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
                require(mode.lower() == "wal", "Storage requires SQLite write-ahead logging")
                self.db.execute(
                    "PRAGMA synchronous=NORMAL" if durability == "wal" else "PRAGMA synchronous=FULL"
                )
            self.initialize(revision, shards, roaming)
            self.maintenance = []
            if durability == "wal":
                for schema, path in zip(self.schemas, paths, strict=True):
                    mode = self.db.execute(f"PRAGMA {schema}.journal_mode=WAL").fetchone()[0]
                    require(mode.lower() == "wal", "Storage requires SQLite write-ahead logging")
                    self.db.execute(f"PRAGMA {schema}.synchronous=NORMAL")
                    connection = self.connect(path, check_same_thread=False, timeout=0)
                    connection.execute("PRAGMA synchronous=NORMAL")
                    self.maintenance.append(connection)
                self.db.execute("PRAGMA wal_autocheckpoint=16384")
            self.reader = self.connect(self.path)
            self.pages = read_pages(self.reader, "main")
            if self.pages and not self.paged:
                self.materialize()
            for shard, uid in self.reader.execute("SELECT shard,uid FROM peers WHERE state IS NULL"):
                self.residents.setdefault(shard, set()).add(uid)
        except BaseException:
            self.close()
            raise

    def connect(self, *args, **kwargs):
        return self.resources.enter_context(closing(sqlite3.connect(*args, **kwargs)))

    def initialize(self, revision, shards, roaming):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for schema in self.schemas:
                for spec in (
                    "meta(id INTEGER PRIMARY KEY,revision TEXT,shards INTEGER)",
                    "worlds(shard INTEGER PRIMARY KEY,frame INTEGER,stamp INTEGER,state TEXT)",
                    "peers(shard INTEGER,uid TEXT,state TEXT,PRIMARY KEY(shard,uid))",
                ):
                    self.db.execute(f"CREATE TABLE IF NOT EXISTS {schema}.{spec}")
                self.db.execute(f"INSERT OR IGNORE INTO {schema}.meta VALUES (1,?,?)", (revision, shards))
                require(
                    self.db.execute(f"SELECT revision,shards FROM {schema}.meta WHERE id=1").fetchone()
                    == (revision, shards),
                    "Store requires matching game revision and shard count",
                )
                if len(self.schemas) > 1:
                    self.db.execute(
                        f"CREATE TABLE IF NOT EXISTS {schema}.live(shard INTEGER,uid TEXT,state TEXT,PRIMARY KEY(shard,uid))"
                    )
                    self.db.execute(
                        f"CREATE TABLE IF NOT EXISTS {schema}.heads(id INTEGER PRIMARY KEY,hash TEXT,parent TEXT,body TEXT)"
                    )
                    self.db.execute(f"INSERT OR IGNORE INTO {schema}.heads VALUES (1,'origin','','')")
                if self.paged:
                    self.db.execute(
                        f"CREATE TABLE IF NOT EXISTS {schema}.pages(shard INTEGER PRIMARY KEY, frame INTEGER NOT NULL,body TEXT NOT NULL)"
                    )
                existing = self.db.execute(
                    f"SELECT 1 FROM {schema}.sqlite_master WHERE type='table' AND name='transfers'"
                ).fetchone()
                if roaming and not existing:
                    require(
                        not any(
                            self.db.execute(f"SELECT 1 FROM {schema}.{t} LIMIT 1").fetchone()
                            for t in ("peers", "worlds")
                        ),
                        "Roaming requires a new store, or an existing roaming store",
                    )
                    self.db.execute(f"CREATE UNIQUE INDEX {schema}.one_location ON peers(uid)")
                    self.db.execute(
                        f"CREATE TABLE {schema}.transfers(request TEXT PRIMARY KEY,uid TEXT NOT NULL,signature TEXT NOT NULL,result TEXT NOT NULL,stamp INTEGER NOT NULL)"
                    )
                require(not existing or roaming, "Reopen this database with --roaming")

    def materialize(self):
        if self.pages:
            self.record(dict(flatten=True))
            self.pages.clear()
            self.residents.clear()

    def temporary(self, shard, uid):
        page = self.pages.get(shard)
        if page and uid in page.links and uid not in page.tracked:
            return page.checkpoint(uid)
        row = self.reader.execute("SELECT state FROM live WHERE shard=? AND uid=?", (shard, uid)).fetchone()
        return json.loads(row[0]) if row else None

    async def checkpoint(self):
        if self.maintenance:

            def run():
                for connection in self.maintenance:
                    connection.execute("PRAGMA wal_checkpoint(PASSIVE)").fetchone()

            await asyncio.to_thread(run)

    def world(self, shard):
        row = self.reader.execute("SELECT state FROM worlds WHERE shard=?", (shard,)).fetchone()
        return row[0] if row else None

    def peer(self, shard, uid):
        row = self.reader.execute(
            "SELECT state FROM peers WHERE shard=? AND uid=?", (shard, uid)
        ).fetchone()
        if row and row[0] is None:
            page = self.pages.get(shard)
            if page and uid in page.tracked:
                return page.checkpoint(uid)
            # A reader may see the commit before its in-memory page is installed.
            return read_pages(self.reader, "main")[shard].checkpoint(uid)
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
        stamp = int(time.time())
        rows = [
            (result["to"], json.dumps(state, allow_nan=False), uid, result["source"])
            for uid, state in states.items()
        ]
        receipt = (result["request"], result["id"], signature, json.dumps(result, allow_nan=False), stamp)
        self.record(dict(transfer=(rows, receipt)))
        self.residents.get(result["source"], set()).difference_update(states)

    def record(self, record, first_only=False):
        with self.db:
            if len(self.schemas) > 1:
                parent = self.db.execute("SELECT hash FROM main.heads WHERE id=1").fetchone()[0]
                body = log_body(record)
                head = (tip(parent, body), parent, body)
            for schema in self.schemas[:1] if first_only else self.schemas:
                apply_record(self.db, schema, record)
                if len(self.schemas) > 1:
                    self.db.execute(f"UPDATE {schema}.heads SET hash=?,parent=?,body=? WHERE id=1", head)

    async def flush_group(self, batch):
        # Shards still waiting for the previous transaction share its successor.
        # Detach the batch before taking it to the thread that owns the SQL write.
        async with self.write_lock:
            self.group = None
            await asyncio.to_thread(self.commit, batch)

    async def save(self, records, first_only=False):
        if first_only or len(self.schemas) == 1:
            async with self.write_lock:
                await asyncio.to_thread(self.commit, records, first_only)
            return
        if self.group is None:
            batch = []
            self.group = (batch, asyncio.create_task(self.flush_group(batch)))
        batch, task = self.group
        batch.extend(records)
        await asyncio.shield(task)

    def commit(self, records, first_only=False):
        def encode(data):
            return json.dumps(data, separators=(",", ":"), allow_nan=False)

        clock = time.perf_counter
        start = clock()
        stamp = int(time.time())
        updated = {}
        changes = []
        members = individual = 0
        frames = []
        for shard, world, players, *extra in records:
            frame = (shard, world["frame"], stamp, encode(world))
            if isinstance(players, PlayerPage):
                require(self.paged, "Inactive page format")
                previous = self.residents.get(shard, set())
                entered = sorted(players.tracked - previous)
                left = [
                    (encode(self.pages[shard].checkpoint(k)), shard, k)
                    for k in sorted(previous - players.tracked)
                ]
                changes.append(
                    (shard, world["frame"], players.encode() if players.links else None, entered, left)
                )
                updated[shard] = players
                frames.append((frame, [], None))
                members += len(players.links)
                individual += len(entered) + len(left)
                continue
            saved = [(shard, k, encode(v)) for k, v in players.items()]
            live = [(shard, k, encode(v)) for k, v in extra[0].items()] if extra else None
            frames.append((frame, saved, live))
            members += len(saved) + len(live or [])
            individual += len(saved) + len(live or [])
        record = dict(frames=frames)
        if changes:
            record["pages"] = changes
        prepared = clock()
        self.record(record, first_only)
        for shard, page in updated.items():
            if page.links:
                self.pages[shard] = page
            else:
                self.pages.pop(shard, None)
            self.residents[shard] = page.tracked.copy()
        self.samples.append(
            (len(frames), members, individual, 1000 * (prepared - start), 1000 * (clock() - prepared))
        )

    def metrics(self):
        rows = list(self.samples)
        report = dict(profile_format="pages" if self.paged else "rows", window=len(rows))
        if rows:
            for i, name in enumerate(("world_frames", "profile_snapshots", "profile_row_writes")):
                report[name] = sum(x[i] for x in rows)
            for i, name in enumerate(("encode_p95_ms", "write_p95_ms"), 3):
                report[name] = round(sorted(r[i] for r in rows)[math.ceil(0.95 * len(rows)) - 1], 3)
        return report

    def close(self):
        self.resources.close()


def inspect_store(path, backup=None, compare=None, expand_profiles=False, player=None, shard=None):
    require(not expand_profiles or backup, "--expand-profiles requires --backup NEW.db")
    require(shard is None or player, "--shard requires --player")
    file = Path(path).resolve()
    require(file.is_file(), "Store does not exist")
    with closing(sqlite3.connect(file.as_uri() + "?mode=ro", uri=True)) as db:
        require(db.execute("PRAGMA quick_check").fetchone() == ("ok",), "Invalid SQLite database")
        result = None
        if compare:
            _, second = pair_paths(file, compare)
            require(second.is_file(), "Comparison store does not exist")
            db.execute("ATTACH DATABASE ? AS twin", (second.as_uri() + "?mode=ro",))
            result = comparison(db)
        revision, shards = db.execute("SELECT revision,shards FROM meta WHERE id=1").fetchone()
        db.execute("BEGIN")
        pages = read_pages(db, "main")
        records = [
            dict(shard=i, frame=f, unix=t, players=n)
            for i, f, t, n in db.execute(
                "SELECT shard,frame,stamp,(SELECT count(*) FROM peers p WHERE p.shard=w.shard) FROM worlds w ORDER BY shard"
            )
        ]
        profile = None
        if player is not None:
            query = "SELECT shard,state FROM peers WHERE uid=?"
            rows = (
                db.execute(query, (player,))
                if shard is None
                else db.execute(query + " AND shard=?", (player, shard))
            )
            matches = rows.fetchmany(2)
            require(matches, "No stored profile for this player")
            require(len(matches) == 1, "Specify --shard for this player")
            index, state = matches[0]
            values = pages[index].checkpoint(player) if state is None else json.loads(state)
            values.pop("_link", None)
            profile = dict(id=player, shard=index, storage="page" if state is None else "row", state=values)
        if backup:
            dest = Path(backup).resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.touch(exist_ok=False)
            with closing(sqlite3.connect(dest)) as copy:
                db.backup(copy)
                if expand_profiles:
                    with copy:
                        flatten(copy, "main")
                        require(
                            not copy.execute("SELECT 1 FROM peers WHERE state IS NULL").fetchone(),
                            "Incomplete profile expansion",
                        )
                require(copy.execute("PRAGMA quick_check").fetchone() == ("ok",), "Invalid backup")
        roaming = bool(
            db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='transfers'").fetchone()
        )
        return dict(
            revision=revision,
            shards=shards,
            worlds=records,
            backup=backup,
            expanded=bool(expand_profiles),
            profile=profile,
            active_pages=[
                dict(shard=shard, players=len(page.links)) for shard, page in sorted(pages.items())
            ],
            page_profiles=db.execute("SELECT COUNT(*) FROM peers WHERE state IS NULL").fetchone()[0],
            comparison=result,
            roaming=roaming,
            transfers=db.execute("SELECT count(*) FROM transfers").fetchone()[0] if roaming else 0,
            profiles_by_shard=[
                (db.execute("SELECT count(*) FROM peers WHERE shard=?", (i,)).fetchone()[0])
                for i in range(shards)
            ],
        )
