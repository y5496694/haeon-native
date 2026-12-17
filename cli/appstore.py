"""Official Aiedue App Store v1.0.0 client and Narae Bird session bridge."""

import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import narae
from spec import Invalid, file_hash, require


def client():
    local = Path(__file__).resolve().parents[1] / ".haeon/store-pack/aiedue_store.py"
    if local.is_file():
        spec = importlib.util.spec_from_file_location("aiedue_store", local)
        api = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(api)
    else:
        try:
            import aiedue_store as api
        except ImportError:
            raise Invalid(
                "Install aiedue-appstore-pack v1.0.0 using requirements-store.txt"
            ) from None
    require(
        "https://" + api.HOST == narae.BASE and api.API == "/domain/api/",
        "Unexpected store origin",
    )
    return api


def authenticate(api, bird):
    narae.session(bird)
    base, token = bird._load_auth(narae.BASE)
    require(base == narae.BASE and token, "Sign into Narae Bird first")
    headers = {"Authorization": "Bearer " + token, "Origin": narae.BASE}
    try:
        me = api.request("GET", api.API + "appstore/me", headers=headers)
    except Exception:
        raise Invalid(
            "스토어 관리자 권한을 확인할 수 없습니다. 나래 세션을 확인하거나 --pack-login을 사용하세요."
        ) from None
    require(
        isinstance(me, dict) and me.get("ok", True) and me.get("active", True),
        "Inactive store account",
    )
    return headers, me


def inspect(a):
    path = Path(a.apk).resolve()
    require(path.is_file() and path.suffix.lower() == ".apk", "Choose an APK file")
    sdk = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")
    require(a.tools or sdk, "Specify Android build-tools with --tools")
    tools = Path(a.tools or Path(sdk) / "build-tools/35.0.0").resolve()
    ext = ".exe" if os.name == "nt" else ""
    java = (
        Path(os.environ["JAVA_HOME"]) / "bin" / ("java" + ext)
        if os.environ.get("JAVA_HOME")
        else shutil.which("java")
    )
    require(java and Path(java).is_file(), "Set JAVA_HOME to a JDK")

    def read(cmd):
        try:
            result = subprocess.run(
                cmd,
                check=False,
                timeout=120,
                capture_output=True,
                stdin=subprocess.DEVNULL,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise Invalid("Check Android build-tools and Java paths") from None
        require(
            result.returncode == 0, "APK 검사 실패. 서명과 Android 패키지를 확인하세요."
        )
        return result.stdout.decode("utf8", "replace")

    digest = file_hash(path)
    certs = read(
        [
            java,
            "-Dfile.encoding=UTF-8",
            "-jar",
            tools / "lib/apksigner.jar",
            "verify",
            "--print-certs",
            path,
        ]
    )
    cert = re.findall(
        r"(?m)^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})", certs
    )
    require(len(cert) == 1, "A single APK signer is required")
    info = read([tools / ("aapt2" + ext), "dump", "badging", path])
    pkg = re.search(
        r"(?m)^package: name='([a-zA-Z][a-zA-Z0-9_.]+)' versionCode='(\d+)' versionName='([^']+)'",
        info,
    )
    require(
        pkg and ".." not in pkg[1] and int(pkg[2]) > 0,
        "Invalid Android package identity",
    )
    label = re.search(r"(?m)^(?:application-label:|application: label=)'([^']+)'", info)
    entry = {
        "name": (a.name or (label[1] if label else pkg[1])).strip(),
        "description": (a.description or "").strip(),
        "packageName": pkg[1],
        "versionCode": int(pkg[2]),
        "versionName": pkg[3],
        "sha256": digest,
        "bytes": path.stat().st_size,
        "signerCertificateSha256": cert[0].lower(),
        "debug": "application-debuggable" in info.splitlines()
        or "CN=Android Debug" in certs,
        "kind": "native",
    }
    for key, field in [
        ("minSdk", "(?:minSdkVersion|sdkVersion)"),
        ("targetSdk", "targetSdkVersion"),
    ]:
        val = re.search(r"(?m)^" + field + r":'(\d+)'", info)
        if val:
            entry[key] = int(val[1])
    require(
        0 < len(entry["name"]) <= 100 and len(entry["description"]) <= 1500,
        "Check store name and description",
    )
    require(file_hash(path) == digest, "APK changed during inspection")
    entry["fileName"] = f"{pkg[1]}-{pkg[2]}.apk"
    return path, entry


def upload(api, auth, path, item, action):
    require(action in ("check", "publish"), "Unsupported operation")
    meta = {k: item[k] for k in ("name", "description")}
    headers = {
        **auth,
        "Content-Type": api.MIME,
        "Content-Length": str(item["bytes"]),
        "X-Apk-Sha256": item["sha256"],
        "X-Store-Meta": base64.b64encode(
            json.dumps(meta, ensure_ascii=False).encode()
        ).decode(),
    }
    require(file_hash(path) == item["sha256"], "APK changed after inspection")
    with path.open("rb") as stream:
        res = api.request("POST", api.API + "appstore/" + action, stream, headers)
    app = res["app"]
    require(res["published"] is (action == "publish"), "Unexpected publication status")
    require(
        all(
            app[k] == item[k] for k in ("packageName", "versionCode", "sha256", "bytes")
        )
        and app.get("publisher"),
        "APK or publisher mismatch",
    )
    if app.get("signerCertificateSha256"):
        require(
            app["signerCertificateSha256"].lower() == item["signerCertificateSha256"],
            "Signer mismatch",
        )
    if res["published"]:
        public = api.lookup(app["packageName"])
        require(
            all(
                public[k] == app[k]
                for k in ("shareId", "publisher", "sha256", "versionCode")
            ),
            "Catalog mismatch",
        )
        res["download"] = api.verify(public)
        require(res["download"]["verified"], "Public download verification failed")
    return res


def command(a):
    act = a.action
    require(not a.confirm or act == "publish", "Only publish accepts --confirm")
    require(act != "publish" or a.confirm, "Explicit approval and --confirm required")
    require(
        bool(a.apk) == (act in ("inspect", "check", "publish", "show", "verify")),
        "Check the file or package argument",
    )
    if act == "logout":
        from storeauth import vault

        return {
            "legacyCredentialCleared": vault("delete") if os.name == "nt" else False
        }
    if act == "login":
        return narae.account(SimpleNamespace(action="login", appstore=True))
    if act == "inspect":
        return {"apk": inspect(a)[1]}
    if act in ("publish", "check"):
        require(
            a.name and a.description and a.description.strip(),
            "Supply --name and --description",
        )
        path, item = inspect(a)
        require(
            not item["debug"] and 0 < item["bytes"] <= 128 * 1024**2,
            "A signed release APK up to 128 MiB is required",
        )
    api = client()
    try:
        if act == "list":
            return {"apps": api.lookup(None)}
        if act in ("show", "verify"):
            row = api.lookup(a.apk)
            return {"app": row} if act == "show" else api.verify(row)
        if a.pack_login:
            require(
                sys.stdin.isatty()
                or (
                    os.getenv("AIEDUE_ADMIN_ID") and os.getenv("AIEDUE_ADMIN_PASSWORD")
                ),
                "Interactive terminal or secret store required",
            )
            return api.run(
                SimpleNamespace(
                    cmd=act,
                    apk=Path(a.apk) if a.apk else None,
                    name=a.name,
                    description=a.description,
                    confirm=a.confirm,
                )
            )
        auth, me = authenticate(api, narae.manager())
        if act == "mine":
            return me
        return upload(api, auth, path, item, act)
    except Exception as exc:
        suffix = (
            " 자동 재전송하지 말고 show로 게시 상태를 확인하세요."
            if act == "publish"
            else ""
        )
        message = (
            str(exc)
            if isinstance(exc, (Invalid, api.Failure))
            else "통신 또는 서버 응답을 확인하세요."
        )
        raise Invalid(message + suffix) from None
