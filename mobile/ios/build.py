"""Build from the portable directory produced by haeon ios."""

import argparse
import json
import platform
import re
import subprocess
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("mode", choices=["simulator", "device", "archive"])
p.add_argument("--team")
a = p.parse_args()
if platform.system() != "Darwin":
    p.error("Requires macOS, CMake and Xcode")
root = Path(__file__).resolve().parent
build = root / ("build-" + a.mode)
sim = a.mode == "simulator"
sdk = "iphonesimulator" if sim else "iphoneos"
dest = "generic/platform=iOS Simulator" if sim else "generic/platform=iOS"
archive = a.mode == "archive"
if archive and not re.fullmatch("[A-Z0-9]{10}", a.team or ""):
    p.error("Archive requires --team and an installed development profile")


def run(*args):
    subprocess.run(args, cwd=root, check=True)


run(
    "cmake",
    "-G",
    "Xcode",
    "-B",
    build,
    "-S",
    root,
    "-DCMAKE_SYSTEM_NAME=iOS",
    "-DCMAKE_OSX_SYSROOT=" + sdk,
    "-DCMAKE_OSX_DEPLOYMENT_TARGET=16.0",
    "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY",
)
args = [
    "xcodebuild",
    "-project",
    build / "Haeon.xcodeproj",
    "-scheme",
    "Haeon",
    "-configuration",
    "Release",
    "-sdk",
    sdk,
    "-destination",
    dest,
    "-derivedDataPath",
    build / "derived",
]
if archive:
    result = build / "Haeon.xcarchive"
    run(*args, "archive", "-archivePath", result, "DEVELOPMENT_TEAM=" + a.team, "SKIP_INSTALL=NO")
    app = result / "Products/Applications/Haeon.app"
else:
    run(*args, "build", "CODE_SIGNING_ALLOWED=NO", "CONFIGURATION_BUILD_DIR=" + str(build / "output"))
    result = app = build / "output/Haeon.app"
for file in ["Haeon", "Info.plist", "game/game.json", "game/scene.vert", "game/scene.frag"]:
    if not (app / file).is_file():
        raise SystemExit("Incomplete build, missing " + file)
print(json.dumps(dict(sdk=sdk, artifact=str(result))))
