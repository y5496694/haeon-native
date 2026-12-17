"""Haeon to Narae Bird. No credential file is read or written by Haeon."""

import getpass
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from spec import Invalid, require
from webbuild import export

BASE = "https://aiedue.ddns.net"
HOME = Path(__file__).resolve().parent


def manager():
    default = Path.home() / "Desktop" / "computer-use-agent" / "narae_bird"
    path = Path(os.environ.get("HAEON_NARAE_BIRD", default)).resolve() / "manager.py"
    require(path.is_file(), "나래버드 관리자 모듈 폴더를 HAEON_NARAE_BIRD로 지정하세요.")
    spec = importlib.util.spec_from_file_location("haeon_narae_bird", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    bird = m.NaraeBirdManager()
    require(bird.load_config()["base_url"].rstrip("/") == BASE, "나래 도메인 게이트웨이 설정을 확인하세요.")
    return bird


def session(bird):
    try:
        r = bird.status()
    except Exception:
        raise Invalid("나래 도메인 연결을 확인하세요.") from None
    require(
        r.get("base_url", "").rstrip("/") == BASE
        and r.get("logged_in")
        and r.get("admin_id")
        and not r.get("auth_error"),
        "유효한 나래 관리자 세션이 필요합니다. haeon narae login",
    )
    return r


def account(a):
    bird = manager()
    want_store = getattr(a, "appstore", False)
    require(not want_store or a.action == "login", "Use narae login --appstore")
    if a.action == "login":
        require(sys.stdin.isatty(), "관리자 로그인은 대화형 터미널에서 실행하세요.")
        user = input("나래 / 에이두 관리자 ID > ").strip()
        password = getpass.getpass("Password > ")
        try:
            bird.login(user, password, base_url=BASE)
        except Exception:
            raise Invalid("나래 관리자 로그인을 확인하세요.") from None
        if want_store:
            import appstore

            appstore.authenticate(appstore.client(), bird)
        del password
    r = session(bird)
    return dict(
        authenticated=True,
        gateway=BASE + "/domain",
        **({"appstore": BASE + "/appstore/"} if want_store else {}),
        domains=len(r["remote_sites"]),
        local=len(r["deployments"]),
    )


def plan(a, r):
    slug = a.slug
    require(
        re.fullmatch("[a-z][a-z0-9-]{2,45}", slug)
        and not slug.endswith("-")
        and slug not in ("domain", "api", "admin", "www"),
        "올바른 나래 도메인 이름을 사용하세요.",
    )
    local = next((v for v in r["deployments"] if v["slug"] == slug), None)
    site = next((v for v in r["remote_sites"] if v["slug"] == slug), None)
    if site or local:
        require(
            a.update and site and local and str(local.get("site_id")) == str(site["id"]),
            "사용 중인 주소입니다. 해온 소유 배포만 --update 가능합니다.",
        )
        require(
            Path(local["work_dir"]).joinpath("origin.json").is_file(), "해온 배포 원본을 찾을 수 없습니다."
        )
    else:
        require(not a.update, "갱신할 배포가 없습니다.")
    taken = {d["port"] for d in r["deployments"] if d["slug"] != slug}
    port = local["port"] if local else a.port
    for candidate in [port] if port else range(8100, 9000):
        if not 8100 <= candidate <= 8999 or candidate in taken:
            continue
        if not local:
            with socket.socket() as s:
                try:
                    s.bind(("127.0.0.1", candidate))
                except OSError:
                    continue
        return candidate, local
    raise Invalid("사용 가능한 로컬 포트가 없습니다.")


def stage(dest, root, game, refs, a, port, write):
    dest.mkdir(exist_ok=True, parents=True)
    race = "circuit" in game
    require(not a.neon or race, "네온 슈터 연동에는 circuit이 필요합니다.")
    node = shutil.which("node") if race else None
    require(not race or node, "기록 검증을 위해 Node.js가 필요합니다.")
    info = export(root, game, dest / "site", a.quality, refs, write)
    cfg = dict(slug=a.slug, port=port, race=race, neon=a.neon, node=node, revision=info["revision"])
    write(dest / "origin.json", cfg)
    shutil.copyfile(HOME / "bird/service.py", dest / "service.py")
    if race:
        shutil.copyfile(HOME / "bird/verify.cjs", dest / "verify.cjs")
        res = subprocess.run(
            [node, str(dest / "verify.cjs"), "pace"], cwd=dest, capture_output=True, timeout=90
        )
        require(not res.returncode, "기준 고스트 주행 검증 실패")
        pace = json.loads(res.stdout)
        require(pace["elapsed"] > 0 and len(pace["samples"]) > 5, "기준 고스트 없음")
        (dest / "pace.json").write_bytes(res.stdout)
    return cfg


def deploy(a, root, game, refs, write):
    bird = manager()
    port, local = plan(a, session(bird))
    workspace = Path(a.workspace).resolve()
    dest = Path(local["work_dir"]).resolve() if local else workspace / a.slug
    require(dest.name == a.slug and dest.parent == workspace, "Workspace 경로를 확인하세요.")
    require(local or not dest.exists(), "이미 있는 폴더입니다. 새 Workspace를 선택하세요.")
    if a.dry_run:
        return dict(authenticated=True, plan=True, url=f"{BASE}/{a.slug}/", port=port, folder=str(dest))
    workspace.mkdir(parents=True, exist_ok=True)
    cmd = '"' + sys.executable + '" -I -B service.py'
    opts = dict(
        slug=a.slug,
        port=port,
        title=game["title"],
        kind_type="data-server" if "circuit" in game else "website",
        work_dir=str(dest),
        start_cmd=cmd,
        description="Haeon Native / " + game["title"],
        published=True,
        autostart=True,
    )
    with tempfile.TemporaryDirectory(dir=workspace) as temp:
        bundle = Path(temp) / a.slug
        stage(bundle, root, game, refs, a, port, write)
        if a.stage_only:
            return _stage_only(bundle, dest, opts, local)
        port2, _ = plan(a, session(bird))
        require(port == port2, "포트가 바뀌었습니다. 다시 확인하세요.")
        if local:
            current = read_settings(dest)
            require(current["slug"] == a.slug and current["port"] == port, "원본 설정이 일치하지 않습니다.")
            bird.stop_deployment(a.slug)
            old = workspace / (a.slug + "-previous-" + str(time.time_ns()))
            dest.rename(old)
            try:
                for file in old.glob("records.sqlite3*"):
                    shutil.copyfile(file, bundle / file.name)
                bundle.rename(dest)
            except Exception:
                if not dest.exists():
                    old.rename(dest)
                bird.start_deployment(a.slug)
                raise
        else:
            bundle.rename(dest)
    try:
        res = bird.deploy_service(**opts)
        require(res.get("remote_status") in ("created", "updated"), "나래 도메인이 등록되지 않았습니다.")
    except Exception:
        raise Invalid(
            "나래 도메인 배포가 완료되지 않았습니다. 나래 관리자의 배포 상태와 로그를 확인하세요."
        ) from None
    url = f"{BASE}/{a.slug}/"
    verified = False
    try:
        with urllib.request.urlopen(url + "api/status", timeout=10) as r:
            verified = json.load(r).get("revision") == game["revision"]
    except Exception:
        pass
    return dict(url=url, port=port, verified=verified, revision=game["revision"])


def _stage_only(bundle, dest, opts, local):
    require(not local, "기존 사이트는 준비 전용으로 덮어쓸 수 없습니다.")
    bundle.rename(dest)
    return dict(staged=True, published=False, deploy=opts)


def read_settings(dest):
    return json.loads((dest / "origin.json").read_text(encoding="utf8"))
