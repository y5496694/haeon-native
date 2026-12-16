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
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from spec import file_hash, require
from terrain import bake

HOME = Path(__file__).resolve().parents[1]
CORE = ["world", "geometry", "model", "physics", "stream", "virtual", "animation"]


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


def android(a, root, game, refs):
    sdk = Path(a.sdk or os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME", "")).resolve()
    ndk = Path(a.ndk or os.environ.get("ANDROID_NDK_HOME") or sdk / "ndk/28.2.13676358").resolve()
    tools = Path(a.tools or sdk / "build-tools/35.0.0").resolve()
    platform_jar = Path(a.jar or sdk / "platforms/android-35/android.jar").resolve()
    host = {"Windows": "windows-x86_64", "Darwin": "darwin-x86_64", "Linux": "linux-x86_64"}[
        platform.system()
    ]
    ext = ".exe" if os.name == "nt" else ""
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
                .replace("__DEBUG__", "false" if a.unsigned else "true")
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
            key = HOME / "bin/debug.android.keystore"
            key.parent.mkdir(exist_ok=True)
            if not key.exists():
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
            call(
                [
                    *sign,
                    "sign",
                    "--ks",
                    key,
                    "--ks-pass",
                    "pass:android",
                    "--out",
                    "debug.apk",
                    "aligned.apk",
                ],
                base,
            )
            call([*sign, "verify", "--verbose", "debug.apk"], base)
        path = base / ("aligned.apk" if a.unsigned else "debug.apk")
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
        debugSigned=not a.unsigned,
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
            + [HOME / "src" / (n + ".cpp") for n in CORE]
            + [HOME / "mobile/runtime.cpp", HOME / "mobile/runtime.hpp"]
        ):
            if path.name in ("renderer.hpp", "platform.hpp", "rays.hpp"):
                continue
            shutil.copyfile(path, base / path.name)
        for name in ("CMakeLists.txt", "Info.plist"):
            src = (base / name).read_text(encoding="utf8")
            (base / name).write_text(
                src.replace("__BUNDLE__", a.bundle).replace("__TITLE__", escape(game["title"])),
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
    return (android if a.cmd == "android" else ios)(a, root, game, refs)
