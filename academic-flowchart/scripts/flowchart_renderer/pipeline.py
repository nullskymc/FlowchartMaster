from __future__ import annotations

from pathlib import Path

from .export import export_png
from .layout import compute_layout, route_edges
from .model import build_diagram_model
from .parser import parse_definition
from .svg import render_svg
from .types import FlowchartInput, RenderResult


def render_flowchart(input_data: FlowchartInput) -> RenderResult:
    """串联完整渲染流程，调用者可以替换任意中间积木。"""
    raw = parse_definition(input_data)
    model = build_diagram_model(raw, input_data)
    layout = compute_layout(model)
    routed = route_edges(layout)
    svg = render_svg(routed)
    svg_path = Path(f"{input_data.export.basename}.svg")
    png_path = export_png(svg, input_data.export)
    warnings = []
    if png_path is None:
        warnings.append(
            "PNG export skipped: install skill dependency with `python3 -m pip install -r academic-flowchart/requirements.txt`, or provide rsvg-convert, inkscape, or ImageMagick magick."
        )
    return RenderResult(svg_path=str(svg_path), png_path=png_path, model=model, warnings=warnings)
