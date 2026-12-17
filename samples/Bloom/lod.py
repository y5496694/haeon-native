"""Rebuild the field mesh with fewer rings, preserving Haryeon's physical rig."""

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

source = Path(__file__).resolve().parents[1] / "Haryeon"
dest = Path(sys.argv[2]).resolve()
assert dest != source
(dest / "assets").mkdir(parents=True, exist_ok=True)
for name in [
    "dynamics.py",
    "motion.py",
    "acting.py",
    "performance.json",
    "wind.json",
    "project.json",
    "retarget.py",
]:
    shutil.copy2(source / name, dest / name)
for name in ("portrait.png", "silk.png"):
    image = Image.open(source / "assets" / name)
    edge = 1024 if name == "portrait.png" else 768
    image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
    image.save(dest / "assets" / name)
text = (source / "atelier.py").read_text(encoding="utf8")
text = text.replace(
    "    start = len(pts)\n    w = n",
    """    ratio = .72 if C=="Portrait" else .385
    if m > 2:
        m = max(2, round(m * ratio))
    n = min(n, max(4 if wrap else 2, round(n * (ratio+.055))))
    start = len(pts)
    w = n""",
)
text = text.replace(
    "for frame in [1, *range(253, 829), 1051]:", "for frame in [490, 491]:"
)
text = text.replace("sc.frame_end = 1051", "sc.frame_end = 491\nsc.frame_start = 490")
text = text.replace('write_camera(D / "project.json")', "")
text = text.replace(
    "export_force_sampling=True,",
    "export_frame_range=True, export_force_sampling=True,",
)
file = dest / "field.py"
file.write_text(text, encoding="utf8")
subprocess.run(
    [
        sys.argv[1],
        "-b",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "-P",
        str(file),
    ],
    check=True,
)
