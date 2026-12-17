"""Publish signed Android packages to the Aiedue Android store."""

import getpass
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import narae
from spec import Invalid, file_hash, require
from storeauth import vault

BASE = narae.BASE
PROJECT = "prj_aiedue_app_store"
CATALOG = "catalog/appstore-catalog.json"
CATALOG_ID = "shr_aiedue_appstore_catalog"
STORE = BASE + "/appstore/"
APK = "application/vnd.android.package-archive"
LIMIT = 8 * 1024 * 1024


def download(share):
    require(isinstance(share, str) and re.fullmatch(r"shr_[a-zA-Z0-9_-]+", share), "Bad share ID")
    return "/db-cloud/" + share + "/download"


def storage(path):
    require(re.fullmatch(r"[a-zA-Z0-9._/-]+", path) and ".." not in path, "Invalid project path")
    return "/db-api/storage/files/" + path + "?projectId=" + PROJECT


def encode(data):
    return json.dumps(data, ensure_ascii=False, indent=2).encode("utf8") + b"\n"


def decode(raw):
    try:
        data = json.loads(raw)
    except (UnicodeError, ValueError):
        raise Invalid("Unexpected Aiedue response") from None
    require(isinstance(data, dict), "Expected an Aiedue object")
    return data


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Api:
    def __init__(self, token=None):
        self.token = token
        self.http = urllib.request.build_opener(NoRedirect)

    def request(self, path, method="GET", body=None, *, verify=None, match=None):
        public = path.startswith("/db-cloud/")
        headers = {"Cache-Control": "no-cache"}
        if public:
            require(method == "GET", "Downloads are read only")
        else:
            require(path.startswith("/db-api/"), "Unexpected Aiedue endpoint")
            if path != "/db-api/auth/login":
                require(self.token, "스토어 로그인이 필요합니다. haeon appstore login")
                headers["Authorization"] = "Bearer " + self.token
        if match:
            headers["If-Match"] = match
        if body is not None:
            headers["Content-Type"] = (
                APK if method == "PUT" and not isinstance(body, bytes) else "application/json"
            )
            if headers["Content-Type"] == APK:
                headers["Content-Length"] = str(os.fstat(body.fileno()).st_size)
        try:
            req = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
            with self.http.open(req, timeout=300 if verify or method == "PUT" else 30) as response:
                if verify:
                    digest = hashlib.sha256()
                    size = 0
                    while chunk := response.read(1024 * 1024):
                        size += len(chunk)
                        require(size <= verify["bytes"], "Unexpected APK length")
                        digest.update(chunk)
                    require(
                        size == verify["bytes"] and digest.hexdigest() == verify["sha256"],
                        "Uploaded APK failed SHA-256 verification.",
                    )
                    return
                raw = response.read(LIMIT + 1)
                require(len(raw) <= LIMIT, "Unexpected response size.")
                return raw, response.headers.get("ETag")
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise Invalid("에이두 앱스토어 관리자 권한을 확인하세요. haeon appstore login") from None
            if exc.code == 412:
                raise Invalid("앱 목록이 변경되어 게시를 중지했습니다.") from None
            raise Invalid(f"Aiedue HTTP {exc.code} during {method}") from None
        except Invalid:
            raise
        except (OSError, ValueError, urllib.error.URLError):
            raise Invalid("에이두 연결에 실패했습니다. 게시 상태를 먼저 확인하세요.") from None

    def shares(self):
        raw, _ = self.request("/db-api/cloud/shares?projectId=" + PROJECT)
        rows = decode(raw).get("shares")
        require(isinstance(rows, list), "Missing project shares")
        active = [
            r for r in rows if not r.get("disabled_at") and not (r.get("security") or {}).get("enabled")
        ]
        require(
            any(r["id"] == CATALOG_ID and r["file_path"] == CATALOG for r in active),
            "에이두 앱스토어 프로젝트와 공개 목록을 확인하세요.",
        )
        return active


def login(user, password):
    require(os.name == "nt", "Use HAEON_AIEDUE_TOKEN outside Windows.")
    require(user.strip() and password, "관리자 계정과 암호가 필요합니다.")
    raw, _ = Api().request(
        "/db-api/auth/login", "POST", encode({"email": user.strip(), "password": password})
    )
    result = decode(raw)
    require(
        result.get("user", {}).get("role") == "admin" and result.get("token"),
        "에이두 관리자 계정이 필요합니다.",
    )
    api = Api(result["token"])
    api.shares()
    vault("write", api.token)
    return {"authenticated": True, "store": STORE}


def session():
    token = os.environ.get("HAEON_AIEDUE_TOKEN") or vault("read")
    require(token, "스토어 세션이 필요합니다. haeon appstore login 또는 haeon narae login --appstore")
    return Api(token)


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
                cmd, check=False, timeout=120, capture_output=True, stdin=subprocess.DEVNULL
            )
        except (OSError, subprocess.TimeoutExpired):
            raise Invalid("Check Android build-tools and Java paths") from None
        require(result.returncode == 0, "APK 검사 실패. 서명과 Android 패키지를 확인하세요.")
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
    cert = re.findall(r"(?m)^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})", certs)
    require(len(cert) == 1, "A single APK signer is required")
    info = read([tools / ("aapt2" + ext), "dump", "badging", path])
    pkg = re.search(
        r"(?m)^package: name='([a-zA-Z][a-zA-Z0-9_.]+)' versionCode='(\d+)' versionName='([^']+)'", info
    )
    require(pkg and ".." not in pkg[1] and int(pkg[2]) > 0, "Invalid Android package identity")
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
        "debug": "application-debuggable" in info.splitlines() or "CN=Android Debug" in certs,
        "kind": "native",
        "publisher": "haeon-native",
    }
    for key, field in [("minSdk", "(?:minSdkVersion|sdkVersion)"), ("targetSdk", "targetSdkVersion")]:
        val = re.search(r"(?m)^" + field + r":'(\d+)'", info)
        if val:
            entry[key] = int(val[1])
    require(
        0 < len(entry["name"]) <= 100 and len(entry["description"]) <= 1500,
        "Check store name and description",
    )
    require(file_hash(path) == digest, "APK changed during inspection")
    entry["fileName"] = f"{pkg[1]}-{pkg[2]}.apk"
    entry["icon"] = entry["name"][0]
    return path, entry


def plan(catalog, entry, update):
    rows = catalog.get("apps")
    require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows), "Invalid store catalog")
    matches = [i for i, row in enumerate(rows) if row.get("packageName") == entry["packageName"]]
    require(len(matches) <= 1, "Duplicate package in catalog")
    if not matches:
        require(not update, "업데이트할 앱이 없습니다.")
        return None
    require(update, "같은 패키지가 이미 등록되어 있습니다. 업데이트는 --update를 사용하세요.")
    old = rows[matches[0]]
    require(
        old.get("publisher") == "haeon-native"
        and old.get("signerCertificateSha256") == entry["signerCertificateSha256"],
        "해온에서 게시한 동일 서명 앱만 갱신할 수 있습니다.",
    )
    require(entry["versionCode"] > int(old["versionCode"]), "versionCode를 올려 주세요.")
    return matches[0]


def upload(a, path, entry):
    require(not a.update or a.publish, "--update requires --publish")
    require(
        not a.publish or not entry["debug"] or a.allow_debug,
        "디버그 APK 공개는 --allow-debug가 필요합니다.",
    )
    if entry["debug"] and a.publish:
        entry["description"] = ("[디버그 빌드] " + entry["description"]).strip()
    dest = f"apks/haeon/{entry['packageName']}/{entry['versionCode']}-{entry['sha256']}/{entry['fileName']}"
    result = {"apk": entry, "path": dest, "uploaded": False, "published": False, "store": STORE}
    api = Api() if a.dry_run else session()
    if a.publish:
        original, _ = api.request(download(CATALOG_ID))
        catalog = decode(original)
        idx = plan(catalog, entry, a.update)
    if a.dry_run:
        return dict(**result, plan="publish" if a.publish else "upload", update=a.update)
    shares = api.shares()
    if a.publish:
        require(api.request(storage(CATALOG))[0] == original, "스토어 공개 목록과 원본이 다릅니다.")
    found = next((r for r in shares if r["file_path"] == dest), None)
    if not found:
        with path.open("rb") as src:
            require(
                hashlib.file_digest(src, "sha256").hexdigest() == entry["sha256"],
                "APK changed before upload",
            )
            src.seek(0)
            api.request(storage(dest), "PUT", src)
    api.request(storage(dest), verify=entry)
    result["uploaded"] = True
    if not a.publish:
        return result

    if found is None:
        request = {"projectId": PROJECT, "path": dest, "security": {"enabled": False}}
        raw, _ = api.request("/db-api/cloud/shares", "POST", encode(request))
        found = decode(raw).get("share") or {}
    sid = found.get("id")
    url = BASE + download(sid)
    api.request(download(sid), verify=entry)
    entry.update(shareId=sid, url=url, downloadUrl=url)
    if idx is None:
        catalog["apps"].append(entry)
    else:
        catalog["apps"][idx] = entry
    current, tag = api.request(storage(CATALOG))
    require(current == original, "업로드 중 앱 목록이 바뀌었습니다. 다시 확인하세요.")
    updated = encode(catalog)
    require(len(updated) <= LIMIT, "Catalog too large")
    api.request(storage(CATALOG), "PUT", updated, match=tag)
    # Do not overwrite another publisher's changes on a failed final check.
    require(api.request(storage(CATALOG))[0] == updated, "저장된 앱 목록을 확인하세요.")
    public = decode(api.request(download(CATALOG_ID))[0])
    require(entry in public.get("apps", []), "업로드가 완료됐지만 앱 목록 공개 여부를 확인하지 못했습니다.")
    result["published"] = True
    return result


def command(a):
    if a.action != "upload":
        require(
            not (a.dry_run or a.update or a.publish or a.allow_debug),
            "Upload options require appstore upload",
        )
    if a.action in ("inspect", "upload"):
        require(a.apk, "Specify the APK path")
        path, entry = inspect(a)
        if a.action == "inspect":
            return {"apk": entry}
        return upload(a, path, entry)
    require(not a.apk, "Unexpected APK argument")
    if a.action == "logout":
        require(vault("delete"), "Failed to clear cached Aiedue credential")
        return {"cleared": True}
    if a.action == "login":
        require(sys.stdin.isatty(), "Use an interactive terminal for appstore login")
        user = input("에이두 관리자 ID (현재 나래 계정 사용 시 Enter) > ").strip()
        if not user:
            user = narae.session(narae.manager())["admin_id"]
        return login(user, getpass.getpass("Password > "))
    api = session()
    api.shares()
    require(
        api.request(storage(CATALOG))[0] == api.request(download(CATALOG_ID))[0],
        "공개 목록과 원본을 확인하세요.",
    )
    return {"authenticated": True, "store": STORE}
