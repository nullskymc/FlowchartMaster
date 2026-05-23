from __future__ import annotations

import math
from dataclasses import replace
from typing import Literal

from .types import (
    DiagramEdge,
    DiagramModel,
    EdgeRouting,
    LayoutDirection,
    LayoutModel,
    PositionedNode,
    RoutedEdge,
)


def compute_layout(model: DiagramModel) -> LayoutModel:
    """计算节点坐标和尺寸；可替换为更强的图布局模块。"""
    levels = assign_levels(model)
    lanes = assign_lanes(model, levels)
    positioned: list[PositionedNode] = []
    horizontal = model.style.direction == "LR"
    x_gap = 260
    y_gap = 150
    margin_x = 380 if not horizontal else 120
    margin_y = 90

    for level, node_ids in levels.items():
        for row, node_id in enumerate(node_ids):
            node = find_node(model, node_id)
            width = max(150, min(260, 24 + max_label_line(node.label) * model.style.font_size * 0.58))
            height = 74 if node.kind != "decision" else 92
            lane = lanes.get(node_id, row)
            x = margin_x + (level * x_gap if horizontal else lane * x_gap)
            y = margin_y + (row * y_gap if horizontal else level * y_gap)
            positioned.append(PositionedNode(**node.__dict__, x=x, y=y, width=width, height=height))

    export = replace(
        model.export,
        width=max(model.export.width, math.ceil(max(n.x + n.width for n in positioned) + margin_x)),
        height=max(model.export.height, math.ceil(max(n.y + n.height for n in positioned) + margin_y)),
    )
    return LayoutModel(
        nodes=positioned,
        edges=[RoutedEdge(**edge.__dict__) for edge in model.edges],
        groups=model.groups,
        style=model.style,
        export=export,
    )


def route_edges(layout: LayoutModel) -> LayoutModel:
    """根据直线、直角线或曲线要求生成 SVG path。"""
    node_map = {node.id: node for node in layout.nodes}
    routed_edges: list[RoutedEdge] = []
    for edge in layout.edges:
        start = node_map[edge.from_id]
        end = node_map[edge.to_id]
        routing = edge.routing or layout.style.edge_routing
        path = edge_path(start, end, routing, layout.style.direction)
        routed_edges.append(replace(edge, path=path))
    return replace(layout, edges=routed_edges)


def assign_levels(model: DiagramModel) -> dict[int, list[str]]:
    incoming = {node.id: 0 for node in model.nodes}
    outgoing: dict[str, list[str]] = {node.id: [] for node in model.nodes}
    for edge in model.edges:
        incoming[edge.to_id] = incoming.get(edge.to_id, 0) + 1
        outgoing.setdefault(edge.from_id, []).append(edge.to_id)
    roots = [node_id for node_id, count in incoming.items() if count == 0] or [model.nodes[0].id]
    remaining_incoming = dict(incoming)
    level_by_id: dict[str, int] = {node_id: 0 for node_id in roots}
    queue = list(roots)
    while queue:
        node_id = queue.pop(0)
        for child_id in outgoing.get(node_id, []):
            level_by_id[child_id] = max(level_by_id.get(child_id, 0), level_by_id[node_id] + 1)
            remaining_incoming[child_id] -= 1
            if remaining_incoming[child_id] == 0:
                queue.append(child_id)
    for node in model.nodes:
        level_by_id.setdefault(node.id, 0)
    levels: dict[int, list[str]] = {}
    for node in model.nodes:
        levels.setdefault(level_by_id[node.id], []).append(node.id)
    return dict(sorted(levels.items()))


def assign_lanes(model: DiagramModel, levels: dict[int, list[str]]) -> dict[str, int]:
    """给 TD 布局分配横向泳道，避免决策分支全部挤在同一竖线。"""
    parents: dict[str, list[DiagramEdge]] = {node.id: [] for node in model.nodes}
    children: dict[str, list[DiagramEdge]] = {node.id: [] for node in model.nodes}
    for edge in model.edges:
        parents.setdefault(edge.to_id, []).append(edge)
        children.setdefault(edge.from_id, []).append(edge)

    lanes: dict[str, int] = {}
    for _, node_ids in levels.items():
        for node_id in node_ids:
            incoming = parents.get(node_id, [])
            if not incoming:
                lanes[node_id] = 0
                continue
            parent_lanes = [lanes.get(edge.from_id, 0) for edge in incoming]
            lanes[node_id] = round(sum(parent_lanes) / len(parent_lanes))
            siblings = children.get(incoming[0].from_id, [])
            if len(siblings) > 1 and len(incoming) == 1:
                index = next((i for i, edge in enumerate(siblings) if edge.to_id == node_id), 0)
                offset = index - (len(siblings) - 1) / 2
                lanes[node_id] = lanes.get(incoming[0].from_id, 0) + round(offset * 2)
    return lanes


def edge_path(start: PositionedNode, end: PositionedNode, routing: EdgeRouting, direction: LayoutDirection) -> str:
    sx, sy = anchor(start, "out", direction)
    ex, ey = anchor(end, "in", direction)
    if routing == "straight":
        return f"M {sx:.1f} {sy:.1f} L {ex:.1f} {ey:.1f}"
    if routing == "curved":
        dx = (ex - sx) * 0.5
        return f"M {sx:.1f} {sy:.1f} C {sx + dx:.1f} {sy:.1f}, {ex - dx:.1f} {ey:.1f}, {ex:.1f} {ey:.1f}"
    if direction == "LR":
        mid_x = (sx + ex) / 2
        return f"M {sx:.1f} {sy:.1f} L {mid_x:.1f} {sy:.1f} L {mid_x:.1f} {ey:.1f} L {ex:.1f} {ey:.1f}"
    mid_y = (sy + ey) / 2
    return f"M {sx:.1f} {sy:.1f} L {sx:.1f} {mid_y:.1f} L {ex:.1f} {mid_y:.1f} L {ex:.1f} {ey:.1f}"


def anchor(node: PositionedNode, side: Literal["in", "out"], direction: LayoutDirection) -> tuple[float, float]:
    if direction == "LR":
        x = node.x if side == "in" else node.x + node.width
        return x, node.y + node.height / 2
    y = node.y if side == "in" else node.y + node.height
    return node.x + node.width / 2, y


def find_node(model: DiagramModel, node_id: str):
    return next(node for node in model.nodes if node.id == node_id)


def max_label_line(label: str) -> int:
    lines = label.splitlines() or [label]
    return max(len(line) for line in lines)
