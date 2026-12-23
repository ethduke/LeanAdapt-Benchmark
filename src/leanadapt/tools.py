"""Launch the packaged study tools in an isolated interpreter."""

from pathlib import Path
import subprocess
import sys


def run(script):
    if sys.version_info < (3, 12):
        raise SystemExit("The study tools require Python 3.12 or later.")
    path = Path(__file__).parent / "study" / script
    return subprocess.call([sys.executable, "-IB", str(path), *sys.argv[1:]])


def review():
    return run("review_check.py")


def study():
    return run("experiment.py")
