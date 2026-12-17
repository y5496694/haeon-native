"""Narae Domain loopback origin. Only manifest files and public game data are served."""

import collections
import contextlib
import gzip
import json
import mimetypes
import re
import secrets
import sqlite3
import subprocess
import threading
import time
import unicodedata
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


config = read(ROOT / "origin.json")
prefix = "/" + config["slug"]
manifest = read(SITE / "manifest.json")
revision = manifest["revision"]
assets = manifest["sha256"]
circuit = config["race"]
linked = config["neon"]
dbfile = ROOT / "records.sqlite3"
guard = threading.Lock()
slots = threading.BoundedSemaphore(2)
sessions = {}
requests = collections.deque()


def connection():
    return sqlite3.connect(dbfile, timeout=6)


with contextlib.closing(connection()) as db:
    db.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS results(
        id INTEGER PRIMARY KEY,rev TEXT NOT NULL,player TEXT NOT NULL,name TEXT NOT NULL,
        ticks INTEGER NOT NULL,best INTEGER NOT NULL,lap_times TEXT NOT NULL,ghost BLOB NOT NULL,
        wins INTEGER,clears INTEGER,stamp INTEGER NOT NULL, UNIQUE(rev,player));
    CREATE INDEX IF NOT EXISTS board ON results(rev,ticks,stamp);
    """)


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def check(ok, msg="잘못된 요청입니다."):
    if not ok:
        raise ValueError(msg)


def ranked():
    with contextlib.closing(connection()) as db:
        rows = db.execute(
            "SELECT id,name,ticks,best,lap_times,wins,clears FROM results WHERE rev=? ORDER BY ticks,stamp,id LIMIT 50",
            (revision,),
        ).fetchall()
        return [
            dict(id=k, name=n, elapsed=t, best=b, laps=json.loads(l), wins=w, clears=c)
            for k, n, t, b, l, w, c in rows
        ]


def login(d):
    name = unicodedata.normalize("NFKC", str(d.get("name", ""))).strip()
    check(
        re.fullmatch("[가-힣ㄱ-ㅎㅏ-ㅣa-zA-Z0-9_]{1,16}", name),
        "한글, 영문, 숫자, _ 로 1~16자를 입력하세요.",
    )
    now = time.monotonic()
    with guard:
        while requests and requests[0] < now - 60:
            requests.popleft()
        check(len(requests) < 80, "잠시 후 다시 시도하세요.")
        requests.append(now)
        for k in list(sessions):
            if sessions[k]["until"] < now:
                del sessions[k]
    account = {}
    if linked:
        req = urllib.request.Request(
            "http://127.0.0.1:8682/api",
            data=encode(dict(op="login", name=name)),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                neon = json.load(r)
        except Exception:
            raise ValueError("네온 슈터 연결을 확인하세요. 연습 주행은 가능합니다.") from None
        check("error" not in neon, "사용 중인 이름이거나 네온 슈터 로그인이 거절되었습니다.")
        check(
            neon.get("name") == name and isinstance(neon.get("account"), dict),
            "프로필 동기화에 실패했습니다.",
        )
        account = {k: int(neon["account"].get(k, 0)) for k in ("wins", "clears")}
    token = secrets.token_urlsafe(32)
    with guard:
        sessions[token] = dict(name=name, until=now + 14400, account=account, ticket=None)
    return dict(name=name, session=token, neon=account, ranking=ranked())


def verify(rows):
    check(type(rows) == list and 1 <= len(rows) <= 36000)
    ticks = 0
    for row in rows:
        check(type(row) == list and len(row) == 4 and all(type(i) == int for i in row))
        n, x, y, b = row
        check(n > 0 and -1000 <= x <= 1000 and -1000 <= y <= 1000 and 0 <= b < 8)
        ticks += n
    check(4100 <= ticks <= 36000, "경기 길이가 잘못되었습니다.")
    check(slots.acquire(False), "서버가 다른 경기를 확인 중입니다. 잠시 후 다시 시도하세요.")
    try:
        proc = subprocess.run(
            [config["node"], str(ROOT / "verify.cjs")],
            cwd=ROOT,
            input=encode(rows),
            capture_output=True,
            timeout=35,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        check(proc.returncode == 0, "입력을 재생한 결과 완주를 확인하지 못했습니다.")
        result = json.loads(proc.stdout)
        check(result["elapsed"] == sum(result["laps"]) and result["elapsed"] > 0)
        return result
    finally:
        slots.release()


def api(op, d):
    check(circuit)
    if op == "login":
        return login(d)
    with guard:
        user = sessions.get(str(d.get("session", "")))
        check(user and time.monotonic() < user["until"], "이름을 다시 입력하세요.")
        if op == "start":
            user["ticket"] = secrets.token_urlsafe(18)
            user["start"] = time.monotonic()
            return {"ticket": user["ticket"]}
        check(
            op == "finish" and user["ticket"] and user["ticket"] == d.get("ticket"),
            "경기를 다시 시작하세요.",
        )
        user["ticket"] = None
        seconds = time.monotonic() - user["start"]
    rows = d.get("inputs")
    check(isinstance(rows, list) and seconds > 55, "경기 시간이 너무 짧습니다.")
    score = verify(rows)
    check(sum(row[0] for row in rows) <= 60 * (seconds + 4), "실시간 주행만 등록할 수 있습니다.")
    name = user["name"]
    key = name.casefold()
    acc = user["account"]
    with contextlib.closing(connection()) as db, db:
        db.execute(
            """INSERT INTO results(rev,player,name,ticks,best,lap_times,ghost,wins,clears,stamp)
        VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(rev,player) DO UPDATE SET
        name=excluded.name,ticks=excluded.ticks,best=excluded.best,lap_times=excluded.lap_times,ghost=excluded.ghost,
        wins=excluded.wins,clears=excluded.clears,stamp=excluded.stamp WHERE excluded.ticks<results.ticks""",
            (
                revision,
                key,
                name,
                score["elapsed"],
                score["best"],
                json.dumps(score["laps"]),
                gzip.compress(encode(score["samples"])),
                acc.get("wins"),
                acc.get("clears"),
                int(time.time()),
            ),
        )
        fastest = db.execute(
            "SELECT ticks FROM results WHERE rev=? AND player=?", (revision, key)
        ).fetchone()[0]
        rank = db.execute(
            "SELECT 1+count(*) FROM results WHERE rev=? AND ticks<?", (revision, fastest)
        ).fetchone()[0]
    return dict(rank=rank, personal=fastest, elapsed=score["elapsed"], ranking=ranked())


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, kind="application/json; charset=utf-8", code=200, cache=None):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", cache or "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def route(self):
        path = unquote(urlsplit(self.path).path)
        if path.startswith(prefix + "/"):
            path = path[len(prefix) :]
        return path.lstrip("/") or "index.html"

    def respond(self, obj):
        self.reply(encode({"ok": True, **obj}))

    def do_GET(self):
        p = self.route()
        if p == "api/status":
            return self.respond(
                dict(service=config["slug"], revision=revision, racing=circuit, neon=linked)
            )
        if circuit:
            if p == "api/ranking":
                return self.respond(dict(ranking=ranked(), pace=read(ROOT / "pace.json")["elapsed"]))
            if p == "api/ghost/pace":
                return self.reply((ROOT / "pace.json").read_bytes())
            m = re.fullmatch(r"api/ghost/([1-9][0-9]{0,9})", p)
            if m:
                with contextlib.closing(connection()) as db:
                    row = db.execute(
                        "SELECT name,ticks,ghost FROM results WHERE rev=? AND id=?", (revision, int(m[1]))
                    ).fetchone()
                if row:
                    return self.respond(
                        dict(name=row[0], elapsed=row[1], samples=json.loads(gzip.decompress(row[2])))
                    )
        f = (SITE / p).resolve()
        if p not in assets or not f.is_relative_to(SITE) or not f.is_file():
            return self.reply(b"{}", code=404)
        kind = {".js": "text/javascript", ".wasm": "application/wasm", ".glb": "model/gltf-binary"}.get(
            f.suffix, mimetypes.guess_type(p)[0] or "application/octet-stream"
        )
        self.reply(f.read_bytes(), kind, cache="no-cache")

    do_HEAD = do_GET

    def do_POST(self):
        try:
            p = self.route()
            check(p in ["api/login", "api/start", "api/finish"])
            check(self.headers.get_content_type() == "application/json")
            n = int(self.headers.get("Content-Length", "0"))
            check(0 < n <= (820000 if p == "api/finish" else 1200))
            data = json.loads(self.rfile.read(n))
            check(isinstance(data, dict))
            self.respond(api(p[4:], data))
        except ValueError as e:
            reason = str(e) if re.match("[가-힣]", str(e)) else "입력 형식을 확인하세요."
            self.reply(encode(dict(ok=False, error=reason)), code=400)
        except Exception:
            self.reply(encode(dict(ok=False, error="기록 서버가 응답하지 않습니다.")), code=503)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", config["port"]), Handler).serve_forever()
