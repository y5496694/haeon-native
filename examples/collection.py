"""Build and verify the nine-scene static web distribution with the engine CLI."""

import argparse
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = {
    "Vesper": "vesper-scene",
    "Northfall": "highlands",
    "Foundry": "foundry",
    "Stride": "stride",
    "Studio": "studio",
    "Atelier": "atelier",
    "Pulse": "pulse",
    "Glade": "glade",
    "Harbor": "harbor",
}


def cli(*args):
    proc = subprocess.run(
        [sys.executable, "-B", str(ROOT / "cli/haeon.py"), *map(str, args)],
        capture_output=True,
        encoding="utf8",
        timeout=300,
    )
    result = json.loads(proc.stdout)
    if proc.returncode or not result["ok"]:
        raise RuntimeError(str(result))
    return result


def build(destination):
    destination = destination.resolve()
    if destination.exists() or destination.suffix.lower() != ".zip":
        raise ValueError("Choose a new ZIP file")
    destination.parent.mkdir(parents=True, exist_ok=True)
    version = cli("doctor")["version"]
    with TemporaryDirectory(dir=destination.parent) as temp:
        base = Path(temp)
        pages = base / "Games.zip"
        with zipfile.ZipFile(pages, "x", zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
            for name, cover in SAMPLES.items():
                game = ROOT / "examples" / name
                if name == "Northfall":
                    game = base / "Hills"
                    cli(
                        "init",
                        game,
                        "--template",
                        "highlands",
                        "--side",
                        128,
                        "--density",
                        5600,
                        "--seed",
                        732,
                    )
                dest = base / name
                cli("web", game, "--out", dest, "--quality", "low" if name == "Northfall" else "medium")
                cli("verify", dest)
                for src in sorted(dest.rglob("*")):
                    if src.is_file():
                        archive.write(src, src.relative_to(base).as_posix())
                archive.write(ROOT / "docs" / (cover + ".png"), "covers/" + name + ".png")
            page = (
                Path(__file__)
                .with_suffix(".html")
                .read_text(encoding="utf-8-sig")
                .replace("__VERSION__", version)
            )
            archive.writestr("index.html", page)
            archive.writestr(
                "PLAY.md",
                """# Haeon Native

압축을 풀고 index.html이 있는 폴더에서 아래 명령을 실행하세요.

```sh
python -m http.server 8000 --bind 127.0.0.1
```

Chrome 등 WebGL 2를 지원하는 브라우저에서 `http://127.0.0.1:8000/`을 여세요.
장면을 선택하고 플레이를 누른 뒤 게임이 준비되면 시작 버튼을 누르세요.
다른 장면을 고르려면 브라우저의 뒤로 가기를 사용하세요. 서버 종료는 Ctrl+C입니다.

모바일·태블릿은 신뢰하는 같은 사설망에서 PC의 실제 사설 IPv4로 위 주소 두 곳을 바꿔 접속합니다.
웹 서버에는 이 배포 폴더만 지정하세요. 이 모음은 싱글플레이입니다.
협동은 별도 Windows SDK에서 `haeon.cmd serve 경로/Foundry --players 4`처럼 개별 게임을 지정하세요.
""",
            )
        with zipfile.ZipFile(pages) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("Archive failed CRC validation")
        pages.rename(destination)
    return dict(
        ok=True,
        path=str(destination),
        version=version,
        games=list(SAMPLES),
        bytes=destination.stat().st_size,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    try:
        print(json.dumps(build(parser.parse_args().out), ensure_ascii=False))
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
        print(json.dumps(dict(ok=False, message=str(error)), ensure_ascii=False))
        sys.exit(2)
