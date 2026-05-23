#!/usr/bin/env python3
"""Create a local virtual environment with PNG export dependencies."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Install academic-flowchart PNG export dependencies.")
    parser.add_argument(
        "--venv",
        default=str(Path(__file__).resolve().parents[1] / ".venv"),
        help="Virtual environment path. Defaults to academic-flowchart/.venv.",
    )
    args = parser.parse_args()

    skill_dir = Path(__file__).resolve().parents[1]
    venv_dir = Path(args.venv)
    requirements = skill_dir / "requirements.txt"
    python_bin = venv_dir / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")

    if not python_bin.exists():
        subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)

    subprocess.run([str(python_bin), "-m", "pip", "install", "-r", str(requirements)], check=True)
    print(f"PNG export dependencies installed in {venv_dir}")
    print(f"Use: {python_bin} {skill_dir / 'scripts/render_flowchart.py'} ...")


if __name__ == "__main__":
    main()
