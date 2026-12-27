"""Simulate an interrupted delivery and a successful second scan."""
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def render(root, name, frames):
    subprocess.run(["ffmpeg", "-v", "error", "-n", "-f", "lavfi", "-i",
                    "testsrc2=size=160x90:rate=24", "-frames:v", str(frames),
                    "-c:v", "mpeg4", str(root / name)], check=True)


def scan(root, expected):
    result = subprocess.run([sys.executable, str(HERE.parent / "shotcheck.py"),
                             str(HERE / "shots.csv"), str(root)])
    if result.returncode != expected:
        raise SystemExit("Unexpected audit result")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        render(root, "arrival.mp4", 24)
        render(root, "rain.mp4", 9)
        print("Interrupted delivery", flush=True)
        scan(root, 1)
        print("After manual recovery", flush=True)
        (root / "rain.mp4").rename(root / "short.mp4")
        for clip in ("bridge", "closeup", "rain"):
            render(root, clip + ".mp4", 24)
        scan(root, 0)
