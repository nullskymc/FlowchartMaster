from __future__ import annotations

import re
import textwrap
import xml.sax.saxutils as xml_escape

from .themes import THEMES
from .types import LayoutModel, PositionedNode, RenderStyle


def render_svg(layout: LayoutModel) -> str:
    """从布局模型直接生成最终 SVG，不依赖 Mermaid 输出。"""
    colors = THEMES.get(layout.style.theme, THEMES["ieee"])
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{layout.export.width}" height="{layout.export.height}" viewBox="0 0 {layout.export.width} {layout.export.height}">',
        f'<rect width="100%" height="100%" fill="{layout.style.background}"/>',
        "<defs>",
        f'<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="{colors["stroke"]}"/></marker>',
        f'<pattern id="hatch" patternUnits="userSpaceOnUse" width="6" height="6"><rect width="6" height="6" fill="{layout.style.background}"/><path d="M0,6 L6,0" stroke="{colors["stroke"]}" stroke-width="0.6"/></pattern>',
        "</defs>",
    ]
    svg.extend(render_groups(layout, colors))
    svg.extend(render_edges(layout, colors))
    svg.extend(render_nodes(layout, colors))
    svg.append("</svg>")
    return "\n".join(svg)


def render_groups(layout: LayoutModel, colors: dict[str, str]) -> list[str]:
    output: list[str] = []
    node_map = {node.id: node for node in layout.nodes}
    font = font_stack(layout.style.font_family)
    for group in layout.groups:
        group_nodes = [node_map[node_id] for node_id in group.node_ids if node_id in node_map]
        if not group_nodes:
            continue
        x = min(node.x for node in group_nodes) - 36
        y = min(node.y for node in group_nodes) - 46
        right = max(node.x + node.width for node in group_nodes) + 36
        bottom = max(node.y + node.height for node in group_nodes) + 36
        output.append(f'<rect x="{x}" y="{y}" width="{right - x}" height="{bottom - y}" rx="18" fill="{colors["group_fill"]}" stroke="{colors["stroke"]}" stroke-dasharray="6 6" opacity="0.55"/>')
        output.append(f'<text x="{x + 18}" y="{y + 26}" font-family="{font}" font-size="{layout.style.font_size}" fill="{colors["text"]}">{escape(group.label)}</text>')
    return output


def render_edges(layout: LayoutModel, colors: dict[str, str]) -> list[str]:
    output: list[str] = []
    font = font_stack(layout.style.font_family)
    for edge in layout.edges:
        dash = ' stroke-dasharray="7 5"' if edge.dashed else ""
        output.append(f'<path d="{edge.path}" fill="none" stroke="{colors["stroke"]}" stroke-width="2" marker-end="url(#arrow)"{dash}/>')
        if edge.label:
            lx, ly = path_midpoint(edge.path)
            output.append(f'<text x="{lx:.1f}" y="{ly - 6:.1f}" text-anchor="middle" font-family="{font}" font-size="{max(11, layout.style.font_size - 2)}" fill="{colors["accent"]}">{escape(edge.label)}</text>')
    return output


def render_nodes(layout: LayoutModel, colors: dict[str, str]) -> list[str]:
    output: list[str] = []
    for node in layout.nodes:
        output.append(node_shape(node, colors))
        output.extend(node_text(node, layout.style, colors))
    return output


def node_shape(node: PositionedNode, colors: dict[str, str]) -> str:
    stroke = colors["stroke"]
    if node.kind == "decision":
        cx = node.x + node.width / 2
        cy = node.y + node.height / 2
        points = f"{cx},{node.y} {node.x + node.width},{cy} {cx},{node.y + node.height} {node.x},{cy}"
        return f'<polygon points="{points}" fill="{colors["decision_fill"]}" stroke="{stroke}" stroke-width="2"/>'
    if node.kind == "terminal":
        fill = colors.get("terminal_fill", colors["node_fill"])
        return f'<rect x="{node.x}" y="{node.y}" width="{node.width}" height="{node.height}" rx="{node.height / 2}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
    if node.kind == "database":
        fill = colors.get("database_fill", colors["node_fill"])
        return f'<rect x="{node.x}" y="{node.y}" width="{node.width}" height="{node.height}" rx="16" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
    if node.kind == "io":
        fill = colors.get("io_fill", colors["node_fill"])
        skew = 14
        cx, cy, w, h = node.x, node.y, node.width, node.height
        points = f"{cx + skew},{cy} {cx + w},{cy} {cx + w - skew},{cy + h} {cx},{cy + h}"
        return f'<polygon points="{points}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
    if node.kind == "component":
        fill = colors.get("component_fill", colors["node_fill"])
        return f'<rect x="{node.x}" y="{node.y}" width="{node.width}" height="{node.height}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="2.5"/>'
    return f'<rect x="{node.x}" y="{node.y}" width="{node.width}" height="{node.height}" rx="10" fill="{colors["node_fill"]}" stroke="{stroke}" stroke-width="2"/>'


def node_text(node: PositionedNode, style: RenderStyle, colors: dict[str, str]) -> list[str]:
    lines = []
    for raw_line in node.label.splitlines():
        lines.extend(textwrap.wrap(raw_line, width=24) or [""])
    line_height = style.font_size * 1.25
    start_y = node.y + node.height / 2 - (len(lines) - 1) * line_height / 2
    font = font_stack(style.font_family)
    output = []
    for index, line in enumerate(lines):
        output.append(
            f'<text x="{node.x + node.width / 2:.1f}" y="{start_y + index * line_height:.1f}" text-anchor="middle" dominant-baseline="middle" font-family="{font}" font-size="{style.font_size}" fill="{colors["text"]}">{escape(line)}</text>'
        )
    return output


# Fallback chain so non-Latin (CJK) glyphs still resolve when the primary
# academic font lacks them. Multi-word names are single-quoted for CSS.
_CJK_FALLBACK = "'PingFang SC', 'Songti SC', 'Noto Sans CJK SC', 'Microsoft YaHei', 'WenQuanYi Zen Hei', sans-serif"


def font_stack(family: str) -> str:
    # Always single-quote the primary family: quoted family names are always
    # valid in CSS, covering names with spaces, slashes, commas, parens, etc.
    return f"'{family}', {_CJK_FALLBACK}"


def path_midpoint(path: str) -> tuple[float, float]:
    """Label anchor point for an edge path.

    For polylines (M/L) the mean of all vertices sits on the line. For cubic
    Béziers (C) the control points are off-curve, so we use the midpoint of the
    start and end coordinates instead of letting control points skew the mean.
    """
    coords = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", path)]
    if len(coords) < 2:
        return 0.0, 0.0
    xs, ys = coords[0::2], coords[1::2]
    if "C" in path:
        return (xs[0] + xs[-1]) / 2, (ys[0] + ys[-1]) / 2
    return sum(xs) / len(xs), sum(ys) / len(ys)


def escape(value: str) -> str:
    return xml_escape.escape(value, {'"': "&quot;"})
