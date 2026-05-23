from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .types import ExportOptions


def export_png(svg: str, options: ExportOptions) -> str | None:
    """从最终 SVG 导出 PNG；优先使用 skill 自带 requirements 声明的 CairoSVG。"""
    svg_path = Path(f"{options.basename}.svg")
    png_path = Path(f"{options.basename}.png")
    svg_path.write_text(svg, encoding="utf-8")

    try:
        import cairosvg  # type: ignore

        cairosvg.svg2png(
            bytestring=svg.encode("utf-8"),
            write_to=str(png_path),
            output_width=options.width * options.scale,
            output_height=options.height * options.scale,
        )
        return str(png_path)
    except Exception:
        pass

    commands = [
        ["rsvg-convert", "-w", str(options.width * options.scale), "-h", str(options.height * options.scale), "-o", str(png_path), str(svg_path)],
        ["inkscape", str(svg_path), "--export-type=png", f"--export-filename={png_path}"],
        ["magick", str(svg_path), str(png_path)],
    ]
    for command in commands:
        if shutil.which(command[0]) is None:
            continue
        subprocess.run(command, check=True)
        return str(png_path)
    return None
