"""Native app packaging. The engine core is linked into both platform players."""

import hashlib
import io
import json
import os
import platform
import re
import shutil
import struct
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from spec import file_hash, require
from terrain import bake

HOME = Path(__file__).resolve().parents[1]
CORE = ["world", "geometry", "model", "physics", "stream", "virtual", "animation", "matching", "replica"]


def call(args, base, env=None):
    proc = subprocess.run(
        list(map(str, args)),
        cwd=base,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf8",
        errors="replace",
        timeout=1200,
        env=env,
    )
    require(proc.returncode == 0, Path(args[0]).name + " failed\n" + proc.stdout[-3500:])
    return proc.stdout


def scene(folder, root, game, refs, ops):
    from spec import ACTIONS

    allowed = set(ACTIONS) | {
        "geometry",
        "step",
        "audit",
        "stream",
        "look",
        "event",
        "inspect",
        "contacts",
        "pose",
        "path",
        "ray",
        "sweep",
        "assert",
        "state",
    }
    if ops is not None:
        require(all(o["op"] in allowed for o in ops), "Unsupported mobile startup operation")
    folder.mkdir(exist_ok=True, parents=True)
    if ops is not None:
        (folder / "startup.json").write_text(json.dumps(ops, ensure_ascii=False), encoding="utf8")
    shader = (HOME / "web/gl.js").read_text(encoding="utf8")
    shared = re.search(r"const shared=\x60(.*?)\x60;", shader, re.S)[1]
    for key, out in (("vertex", "scene.vert"), ("fragment", "scene.frag")):
        match = re.search("const " + key + r"=\x60(.*?)\x60\+shared\+\x60(.*?)\x60;", shader, re.S)
        (folder / out).write_text(match[1] + shared + match[2], encoding="utf8")
    textures = {}

    def image(key, data):
        from PIL import Image

        with Image.open(io.BytesIO(data)) as src:
            require(src.width * src.height <= 64000000, "Oversized image")
            tex = src.convert("RGBA")
            tex.thumbnail((4096, 4096))
            name = "textures/" + str(len(textures)) + ".rgba"
            (folder / name).parent.mkdir(exist_ok=True)
            (folder / name).write_bytes(tex.tobytes())
            textures[key] = dict(path=name, width=tex.width, height=tex.height)

    for key, name in game["assets"].items():
        dst = folder / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, dst)
        require(file_hash(dst) == refs[key]["sha256"], "Changed asset")
        if dst.suffix in (".png", ".jpg", ".jpeg"):
            image(key, dst.read_bytes())
        if dst.suffix == ".glb":
            data = dst.read_bytes()
            n = struct.unpack_from("<I", data, 12)[0]
            meta = json.loads(data[20 : 20 + n])
            for j, img in enumerate(meta.get("images", [])):
                view = meta["bufferViews"][img["bufferView"]]
                offset = 28 + n + view.get("byteOffset", 0)
                image(f"@{key}/{j}", data[offset : offset + view["byteLength"]])
    result = bake(game, folder)
    (folder / "game.json").write_text(
        json.dumps({**result, "mobileTextures": textures}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf8",
    )


def emulator_test(a, apk, revision, adb):
    # The serial must belong to an emulator. Never choose a device implicitly.
    command = [str(adb), "-P", str(a.adb_port), "-s", a.emulator]

    def command_bytes(*args, required=True, timeout=20):
        proc = subprocess.run([*command, *args], capture_output=True, timeout=timeout)
        if required:
            require(proc.returncode == 0, proc.stderr.decode("utf8", "replace")[-600:] or "ADB call failed")
        return proc.stdout if proc.returncode == 0 else b""

    def text(*args, **kwargs):
        return command_bytes(*args, **kwargs).decode("utf8", "replace").strip()

    require(
        text("shell", "getprop", "ro.kernel.qemu") == "1"
        or text("shell", "getprop", "ro.boot.qemu") == "1",
        "Expected Android emulator",
    )
    require(text("shell", "getprop", "sys.boot_completed") == "1", "Emulator is not ready")
    require(not text("shell", "pm", "path", a.bundle, required=False), "Use a new test bundle identifier")
    installed = text("install", str(apk), timeout=150)
    require("Success" in installed, installed[-800:])
    launched = text("shell", "am", "start", "-W", "-n", a.bundle + "/dev.haeon.Player", timeout=60)
    require("Status: ok" in launched, launched[-800:])
    deadline = time.monotonic() + 100
    report = None
    dimensions = ""
    while time.monotonic() < deadline:
        time.sleep(0.6)
        if report is None:
            contents = text(
                "exec-out", "run-as", a.bundle, "cat", "files/haeon-report.json", required=False
            )
            if not contents.startswith("{"):
                continue
            report = json.loads(contents)
            if not report.get("ok"):
                break
            if a.expect_zone is not None and report.get("zone") != a.expect_zone:
                report = None
                continue
        dimensions = text("exec-out", "run-as", a.bundle, "cat", "files/frame.ok", required=False)
        if re.fullmatch(r"[0-9]+x[0-9]+", dimensions):
            break
        dimensions = ""
    require(report, "No replay report from " + a.bundle)
    if a.report:
        with Path(a.report).open("x", encoding="utf8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
    require(report.get("ok"), str(report.get("error", "Replay failed")))
    require(
        report["snapshot"]["revision"] == revision and dimensions, "Failed first frame or wrong revision"
    )
    if a.capture:
        image = command_bytes("exec-out", "screencap", "-p")
        require(image.startswith(b"\x89PNG\r\n\x1a\n"), "Expected emulator PNG")
        with Path(a.capture).open("xb") as stream:
            stream.write(image)
    return dict(
        serial=a.emulator,
        bundle=a.bundle,
        display=dimensions,
        frame=report["snapshot"]["frame"],
        zone=report.get("zone"),
        won=report["snapshot"]["won"],
        report=a.report,
        capture=a.capture,
    )


def android(a, root, game, refs):
    require(
        0 < a.version_code <= 2100000000
        and re.fullmatch(r"[0-9a-zA-Z][0-9a-zA-Z.+_-]{0,63}", a.version_name),
        "Check Android version code and version name",
    )
    require(not a.key_alias or a.keystore, "--key-alias requires --keystore")
    if a.keystore:
        require(
            Path(a.keystore).is_file() and a.key_alias and os.environ.get("HAEON_KEYSTORE_PASSWORD"),
            "Release signing needs --keystore, --key-alias and HAEON_KEYSTORE_PASSWORD",
        )
        require(not a.emulator, "Emulator diagnostics need debug signing")
    if a.expect_zone is not None:
        require(
            a.emulator and a.endpoint and 0 <= a.expect_zone < 128,
            "--expect-zone needs an online emulator test and zone 0..127",
        )
    sdk = Path(a.sdk or os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME", "")).resolve()
    ndk = Path(a.ndk or os.environ.get("ANDROID_NDK_HOME") or sdk / "ndk/28.2.13676358").resolve()
    tools = Path(a.tools or sdk / "build-tools/35.0.0").resolve()
    platform_jar = Path(a.jar or sdk / "platforms/android-35/android.jar").resolve()
    host = {"Windows": "windows-x86_64", "Darwin": "darwin-x86_64", "Linux": "linux-x86_64"}[
        platform.system()
    ]
    ext = ".exe" if os.name == "nt" else ""
    adb = Path(a.adb or sdk / "platform-tools" / ("adb" + ext)).resolve()
    if a.emulator:
        require(
            re.fullmatch("emulator-[0-9]{4,5}", a.emulator) and 1 <= a.adb_port <= 65535,
            "Invalid emulator or port",
        )
        require(
            (a.ops is not None or a.endpoint) and not a.unsigned and adb.is_file(),
            "Emulator check requires adb, --ops or --connect, and debug signing",
        )
        for output, suffix in ((a.report, ".json"), (a.capture, ".png")):
            if output:
                dst = Path(output)
                require(not dst.exists() and dst.suffix == suffix, "Choose a new " + suffix + " output")
                dst.parent.mkdir(parents=True, exist_ok=True)
        require(
            not a.report or Path(a.report).resolve() != Path(a.capture or ".").resolve(),
            "Distinct output paths required",
        )
    else:
        require(not a.report and not a.capture, "Use --emulator for reports")
    cxx = ndk / "toolchains/llvm/prebuilt" / host / "bin" / ("clang++" + ext)
    jdk = os.environ.get("JAVA_HOME")

    def java(name):
        exe = Path(jdk) / "bin" / (name + ext) if jdk else shutil.which(name)
        require(exe and Path(exe).is_file(), "Missing JDK tool " + name)
        return exe

    require(
        cxx.is_file() and (tools / ("aapt2" + ext)).is_file() and platform_jar.is_file(),
        "Provide Android SDK, NDK and build-tools paths",
    )
    output = Path(a.out).resolve()
    require(not output.exists() and output.suffix == ".apk", "Choose a new .apk output")
    output.parent.mkdir(parents=True, exist_ok=True)
    abis = ["arm64-v8a", "x86_64"] if a.abi == "both" else [a.abi]
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".haeon-android-") as tmp:
        base = Path(tmp)
        scene(base / "assets/game", root, game, refs, a.ops)
        stamp = hashlib.sha256((game["revision"] + json.dumps(a.ops)).encode())
        for name in ("game.json", "scene.vert", "scene.frag"):
            stamp.update((base / "assets/game" / name).read_bytes())

        def render(name):
            src = (HOME / "mobile/android" / name).read_text(encoding="utf8")
            title = escape(game["title"], {'"': "&quot;"})
            (base / name).write_text(
                src.replace("__TITLE__", title)
                .replace("__REV__", stamp.hexdigest())
                .replace(
                    "__NETWORK__",
                    '<uses-permission android:name="android.permission.INTERNET"/>' if a.endpoint else "",
                )
                .replace(
                    "__CLEAR__", "true" if a.endpoint and a.endpoint.startswith("http://") else "false"
                )
                .replace("__DEBUG__", "false" if a.unsigned or a.keystore else "true")
                .replace("__VERSION_CODE__", str(a.version_code))
                .replace("__VERSION_NAME__", a.version_name)
                .replace("__BUNDLE__", a.bundle),
                encoding="utf8",
            )

        render("AndroidManifest.xml")
        render("Player.java")
        call(
            [
                tools / ("aapt2" + ext),
                "link",
                "-I",
                platform_jar,
                "--manifest",
                "AndroidManifest.xml",
                "-A",
                "assets",
                "-o",
                "base.apk",
            ],
            base,
        )
        call(
            [
                java("javac"),
                "-encoding",
                "UTF-8",
                "-source",
                "8",
                "-target",
                "8",
                "-bootclasspath",
                platform_jar,
                "-d",
                "classes",
                "Player.java",
            ],
            base,
        )
        call(
            [
                java("java"),
                "-cp",
                tools / "lib/d8.jar",
                "com.android.tools.r8.D8",
                "--min-api",
                "28",
                "--lib",
                platform_jar,
                "--output",
                ".",
                *sorted(base.rglob("*.class")),
            ],
            base,
        )
        with zipfile.ZipFile(base / "base.apk", "a", zipfile.ZIP_DEFLATED) as apk:
            apk.write(base / "classes.dex", "classes.dex")
            for abi in abis:
                arch = "aarch64" if abi == "arm64-v8a" else "x86_64"
                files = [HOME / "src" / (k + ".cpp") for k in CORE] + [
                    HOME / "mobile/runtime.cpp",
                    HOME / "mobile/android/bridge.cpp",
                ]
                lib = base / ("lib" + arch + ".so")
                call(
                    [
                        cxx,
                        "--target=" + arch + "-linux-android28",
                        "-std=c++20",
                        "-O2",
                        "-fPIC",
                        "-fvisibility=hidden",
                        "-static-libstdc++",
                        "-shared",
                        "-Wl,--no-undefined",
                        "-Wl,-z,max-page-size=16384",
                        "-Wl,--build-id=sha1",
                        "-Wl,-soname,libhaeon.so",
                        "-Wl,-s",
                        "-I",
                        HOME / "src",
                        *files,
                        "-lGLESv3",
                        "-llog",
                        "-o",
                        lib,
                    ],
                    base,
                )
                apk.write(lib, "lib/" + abi + "/libhaeon.so")
        call([tools / ("zipalign" + ext), "-f", "4", "base.apk", "aligned.apk"], base)
        if not a.unsigned:
            key = Path(a.keystore).resolve() if a.keystore else HOME / "bin/debug.android.keystore"
            key.parent.mkdir(exist_ok=True)
            if not a.keystore and not key.exists():
                call(
                    [
                        java("keytool"),
                        "-genkeypair",
                        "-dname",
                        "CN=Android Debug,O=Android,C=US",
                        "-keyalg",
                        "RSA",
                        "-keysize",
                        "2048",
                        "-validity",
                        "3650",
                        "-alias",
                        "androiddebugkey",
                        "-keystore",
                        key,
                        "-storepass",
                        "android",
                        "-keypass",
                        "android",
                    ],
                    base,
                )
            sign = [java("java"), "-jar", tools / "lib/apksigner.jar"]
            options = ["--ks-pass", "pass:android"]
            if a.keystore:
                options = ["--ks-key-alias", a.key_alias, "--ks-pass", "env:HAEON_KEYSTORE_PASSWORD"]
                if os.environ.get("HAEON_KEY_PASSWORD"):
                    options.extend(["--key-pass", "env:HAEON_KEY_PASSWORD"])
            call([*sign, "sign", "--ks", key, *options, "--out", "signed.apk", "aligned.apk"], base)
            call([*sign, "verify", "--verbose", "signed.apk"], base)
        path = base / ("aligned.apk" if a.unsigned else "signed.apk")
        with zipfile.ZipFile(path) as pkg:
            for name in ("assets/game/game.json", "classes.dex", "AndroidManifest.xml"):
                require(name in pkg.namelist(), "Packaging error " + name)
            for abi in abis:
                elf = pkg.read("lib/" + abi + "/libhaeon.so")
                require(
                    elf.startswith(b"\x7fELF") and b"Java_dev_haeon_Player_draw" in elf,
                    "Missing native entry point",
                )
        path.rename(output)
    return dict(
        path=str(output),
        abis=abis,
        debugSigned=not (a.unsigned or a.keystore),
        releaseSigned=bool(a.keystore),
        versionCode=a.version_code,
        versionName=a.version_name,
        test=emulator_test(a, output, game["revision"], adb) if a.emulator else None,
        sha256=file_hash(output),
        revision=game["revision"],
    )


def ios(a, root, game, refs):
    output = Path(a.out).resolve()
    require("_" not in a.bundle, "Underscores are invalid in iOS bundle IDs")
    require(not output.exists(), "Choose a new iOS project directory")
    require(
        a.mode == "project" or platform.system() == "Darwin",
        "Use --mode project on this host. Running Xcode requires a Mac.",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".haeon-ios-") as tmp:
        base = Path(tmp) / "app"
        shutil.copytree(HOME / "mobile/ios", base)
        scene(base / "game", root, game, refs, a.ops)
        for path in (
            list((HOME / "src").glob("*.hpp"))
            + list((HOME / "src").glob("*.inl"))
            + [HOME / "src" / (n + ".cpp") for n in CORE]
            + [HOME / "mobile/runtime.cpp", HOME / "mobile/runtime.hpp"]
        ):
            if path.name in (
                "renderer.hpp",
                "platform.hpp",
                "rays.hpp",
                "winclient.hpp",
                "roster.hpp",
                "pathgpu.hpp",
                "pathmaps.hpp",
            ):
                continue
            shutil.copyfile(path, base / path.name)
        for name in ("CMakeLists.txt", "Info.plist"):
            src = (base / name).read_text(encoding="utf8")
            (base / name).write_text(
                src.replace("__BUNDLE__", a.bundle)
                .replace("__TITLE__", escape(game["title"]))
                .replace(
                    "__NETWORK__",
                    "<key>NSLocalNetworkUsageDescription</key><string>Connect to the configured game server.</string><key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>"
                    if a.endpoint
                    else "",
                ),
                encoding="utf8",
            )
        base.rename(output)
    result = dict(project=str(output), revision=game["revision"], mode=a.mode)
    if a.mode != "project":
        cmd = ["python3", "build.py", a.mode]
        if a.team:
            cmd += ["--team", a.team]
        result["build"] = json.loads(call(cmd, output).splitlines()[-1])
    return result


def package(a, root, game, refs):
    require(
        re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+", a.bundle), "Invalid app identifier"
    )
    if a.endpoint:
        game = {**game, "endpoint": a.endpoint, "qaReport": bool(getattr(a, "emulator", None))}
    return (android if a.cmd == "android" else ios)(a, root, game, refs)
