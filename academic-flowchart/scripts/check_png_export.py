#!/usr/bin/env python3
"""Check whether the academic-flowchart PNG export toolchain is available."""

from __future__ import annotations

import importlib.util
import json
import shutil


def main() -> None:
    converters = {
        "cairosvg": importlib.util.find_spec("cairosvg") is not None,
        "rsvg-convert": shutil.which("rsvg-convert") is not None,
        "inkscape": shutil.which("inkscape") is not None,
        "magick": shutil.which("magick") is not None,
    }
    available = [name for name, ok in converters.items() if ok]
    print(
        json.dumps(
            {
                "png_export_available": bool(available),
                "available_converters": available,
                "checked_converters": converters,
                "recommended_install": "python3 -m pip install -r academic-flowchart/requirements.txt",
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
