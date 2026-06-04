from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import render_flowchart
from .themes import THEMES
from .types import ExportOptions, FlowchartInput, RenderStyle


def read_source(path: str | None, inline: str | None) -> str:
    if inline is not None:
        return inline
    if path is None:
        raise SystemExit("Provide an input file or --text.")
    return Path(path).read_text(encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a custom SVG/PNG flowchart from a definition.")
    parser.add_argument("input", nargs="?", help="Input definition file.")
    parser.add_argument("--text", help="Inline natural-language or definition text.")
    parser.add_argument("--format", choices=["natural", "mermaid", "json", "yaml", "outline"], default="outline")
    parser.add_argument("--theme", choices=sorted(THEMES), default="ieee")
    parser.add_argument("--direction", choices=["TD", "LR"], default=None, help="Layout direction. Overrides any direction in the definition. Default: auto-detect, else TD.")
    parser.add_argument("--routing", choices=["straight", "orthogonal", "curved"], default="orthogonal")
    parser.add_argument("--font", default="Times New Roman")
    parser.add_argument("--basename", default="flowchart")
    parser.add_argument("--width", type=int, default=1600)
    parser.add_argument("--height", type=int, default=1000)
    parser.add_argument("--scale", type=int, default=2)
    parser.add_argument("--require-png", action="store_true", help="Exit with an error if PNG export is unavailable.")
    args = parser.parse_args()

    source = read_source(args.input, args.text)
    result = render_flowchart(
        FlowchartInput(
            source=source,
            format=args.format,
            style=RenderStyle(
                direction=args.direction,
                edge_routing=args.routing,
                font_family=args.font,
                theme=args.theme,
            ),
            export=ExportOptions(
                basename=args.basename,
                width=args.width,
                height=args.height,
                scale=args.scale,
            ),
        )
    )
    if args.require_png and result.png_path is None:
        raise SystemExit(result.warnings[0])
    print(
        json.dumps(
            {"svg": result.svg_path, "png": result.png_path, "warnings": result.warnings},
            ensure_ascii=False,
            indent=2,
        )
    )
