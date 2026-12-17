"""Reproduce the Narae Horizon showcase from the actual 60 Hz Haeon simulation.
Requires a Windows player, Python with NumPy and the FFmpeg CLI.
"""

import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HOME = Path(__file__).resolve().parents[1]
RATE = 44100
STEP = 6
FPS = 30


def run(command, project, *args):
    result = subprocess.run(
        [sys.executable, "-B", str(HOME / "cli/haeon.py"), command, str(project), *map(str, args)],
        capture_output=True,
        encoding="utf8",
        errors="replace",
    )
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout)[-1500:])
    return json.loads(result.stdout)


def mix(project, route, out):
    game = json.loads((project / "project.json").read_text(encoding="utf8"))
    ops = []
    for item in json.loads(route.read_text(encoding="utf8")):
        if item["op"] != "step" or item["frames"] % STEP:
            raise ValueError("Showcase steps must be multiples of six ticks")
        for i in range(0, item["frames"], STEP):
            args = {**item, "frames": STEP}
            if i:
                args.pop("buttons", None)
            ops.extend([args, {"op": "state"}])
    sample = out.with_suffix(".json")
    sample.write_text(json.dumps(ops), encoding="utf8")
    d = run("simulate", project, "--ops", "@" + str(sample), "--timeout", 160)
    states = [item["snapshot"]["state"] for item in d["results"]]
    period = STEP * RATE // 60
    length = len(states) * period
    output = np.zeros(length)

    def signal(key, default=0):
        return np.interp(
            np.arange(length),
            np.arange(1, len(states) + 1) * period,
            [state.get(key, default) for state in states],
        )

    for event in d["events"]:
        for action in game["rules"].get(event["rule"], {}).get("actions", []):
            if action["op"] != "sound":
                continue
            key = action["asset"]
            with wave.open(str(project / game["assets"][key])) as s:
                if (s.getsampwidth(), s.getnchannels(), s.getframerate()) != (2, 1, RATE):
                    raise ValueError("Expected mono 16-bit 44100 Hz PCM")
                data = np.frombuffer(s.readframes(s.getnframes()), dtype="<i2") * 10 ** (action["db"] / 20)
            if action.get("loop"):
                if key == "motor":
                    indices = np.cumsum(np.clip(signal("rpm", 950) / 3000, 0.31, 2.9)) % len(data)
                    output += np.interp(indices, np.arange(len(data)), data) * (
                        0.48 + 0.52 * np.clip(signal("load"), 0, 1)
                    )
                elif key == "air":
                    output += np.resize(data, length) * np.clip(signal("speed") / 172, 0, 1)
                elif key == "skid":
                    output += np.resize(data, length) * signal("scrub")
            else:
                start = event["frame"] * (RATE // 60)
                output[start : start + len(data)] += data[: length - start]
    fade = min(RATE, length)
    output[-fade:] *= np.linspace(1, 0, fade)
    with wave.open(str(out), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", "none"))
        w.writeframes((output * 28500 / max(1, np.max(abs(output)))).astype("<i2").tobytes())
    return length * FPS // RATE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=HOME / "examples/Marea")
    parser.add_argument("--route",type=Path)
    parser.add_argument("--frames", type=Path, help="Reuse an existing 30 fps showcase frame directory")
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    if a.out.exists():
        parser.error("Choose a new output file")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    project = a.project.resolve()
    route = a.route.resolve() if a.route else project / "showcase.json"
    with tempfile.TemporaryDirectory(dir=a.out.parent) as scratch:
        wav = Path(scratch) / "score.wav"
        n = mix(project, route, wav)
        frames = a.frames or Path(scratch) / "frames"
        if a.frames is None:
            run(
                "record",
                project,
                "--ops",
                "@" + str(route),
                "--out",
                frames,
                "--fps",
                FPS,
                "--quality",
                "high",
                "--size",
                "1280x720",
                "--timeout",
                1800,
            )
        if len(list(frames.glob("frame_*.png"))) != n or any(
            not (frames / f"frame_{j:06d}.png").is_file() for j in range(n)
        ):
            raise ValueError(f"Expected {n} contiguous PNG frames")
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-n",
                "-nostdin",
                "-framerate",
                str(FPS),
                "-i",
                str(frames / "frame_%06d.png"),
                "-i",
                str(wav),
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "16",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-shortest",
                str(a.out),
            ],
            check=True,
        )
    print(json.dumps(dict(ok=True, path=str(a.out), frames=n, seconds=n / FPS)))


if __name__ == "__main__":
    main()
