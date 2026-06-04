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
    back_edges = find_back_edges(model)
    levels = assign_levels(model, back_edges)
    lanes = assign_lanes(model, levels, back_edges)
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

    # Shift all nodes right if any extend past the left margin
    if not horizontal:
        min_x = min(n.x for n in positioned)
        if min_x < margin_x:
            shift = margin_x - min_x
            for n in positioned:
                n.x += shift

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


def find_back_edges(model: DiagramModel) -> set[tuple[str, str]]:
    """Iterative DFS (explicit stack) cycle detection.

    Returns the set of back edges (edges that close a cycle). Iterative to avoid
    Python's recursion limit on long chains (e.g. 1000+ node linear pipelines).
    """
    adj: dict[str, list[str]] = {node.id: [] for node in model.nodes}
    for edge in model.edges:
        adj.setdefault(edge.from_id, []).append(edge.to_id)

    WHITE, GRAY, BLACK = 0, 1, 2
    color: dict[str, int] = {node.id: WHITE for node in model.nodes}
    back_edges: set[tuple[str, str]] = set()

    for node in model.nodes:
        if color[node.id] != WHITE:
            continue
        color[node.id] = GRAY
        stack: list[tuple[str, object]] = [(node.id, iter(adj.get(node.id, [])))]
        while stack:
            current, children = stack[-1]
            for child_id in children:  # iterator state is preserved across resumes
                shade = color.get(child_id, WHITE)
                if shade == GRAY:
                    back_edges.add((current, child_id))
                elif shade == WHITE:
                    color[child_id] = GRAY
                    stack.append((child_id, iter(adj.get(child_id, []))))
                    break
            else:
                color[current] = BLACK
                stack.pop()
    return back_edges


def assign_levels(model: DiagramModel, back_edges: set[tuple[str, str]]) -> dict[int, list[str]]:
    """Longest-path level assignment. Back edges are excluded so cycles don't
    collapse the whole graph into level 0.
    """
    # Topological sort ignoring back edges
    incoming: dict[str, int] = {node.id: 0 for node in model.nodes}
    outgoing: dict[str, list[str]] = {node.id: [] for node in model.nodes}
    for edge in model.edges:
        if (edge.from_id, edge.to_id) not in back_edges:
            incoming[edge.to_id] = incoming.get(edge.to_id, 0) + 1
            outgoing[edge.from_id].append(edge.to_id)

    roots = [nid for nid, count in incoming.items() if count == 0]
    if not roots:
        roots = [model.nodes[0].id]

    remaining = dict(incoming)
    level_by_id: dict[str, int] = {nid: 0 for nid in roots}
    queue = list(roots)
    while queue:
        node_id = queue.pop(0)
        for child_id in outgoing.get(node_id, []):
            level_by_id[child_id] = max(level_by_id.get(child_id, 0), level_by_id[node_id] + 1)
            remaining[child_id] -= 1
            if remaining[child_id] == 0:
                queue.append(child_id)

    for node in model.nodes:
        level_by_id.setdefault(node.id, 0)

    levels: dict[int, list[str]] = {}
    for node in model.nodes:
        levels.setdefault(level_by_id[node.id], []).append(node.id)
    return dict(sorted(levels.items()))


def assign_lanes(model: DiagramModel, levels: dict[int, list[str]], back_edges: set[tuple[str, str]]) -> dict[str, int]:
    """Spread same-level nodes horizontally with sibling fan-out and collision
    resolution so nodes at the same level never overlap. Back edges are ignored
    so a loop's far endpoint doesn't pull a node off its ideal lane.
    """
    parents: dict[str, list[DiagramEdge]] = {}
    children: dict[str, list[DiagramEdge]] = {}
    for node in model.nodes:
        parents[node.id] = []
        children[node.id] = []
    for edge in model.edges:
        if (edge.from_id, edge.to_id) in back_edges:
            continue
        parents.setdefault(edge.to_id, []).append(edge)
        children.setdefault(edge.from_id, []).append(edge)

    lanes: dict[str, int] = {}
    used_lanes: dict[int, set[int]] = {}  # level_idx -> set of used lane numbers

    for level_idx, node_ids in levels.items():
        used_lanes[level_idx] = set()

        # First pass: compute desired lane for each node
        desired: dict[str, int] = {}
        for node_id in node_ids:
            incoming = parents.get(node_id, [])
            if incoming:
                parent_lanes = [lanes.get(e.from_id, 0) for e in incoming]
                desired[node_id] = round(sum(parent_lanes) / len(parent_lanes))
            else:
                desired[node_id] = 0

        # Sibling spread: if multiple children share the SAME single parent,
        # offset them around the parent's lane
        for node_id in node_ids:
            incoming = parents.get(node_id, [])
            if len(incoming) != 1:
                continue
            parent_id = incoming[0].from_id
            siblings = children.get(parent_id, [])
            same_level_siblings = [e.to_id for e in siblings if e.to_id in node_ids]
            if len(same_level_siblings) <= 1:
                continue
            idx = same_level_siblings.index(node_id)
            offset = idx - (len(same_level_siblings) - 1) / 2
            desired[node_id] = lanes.get(parent_id, 0) + round(offset)

        # Second pass: assign lanes resolving collisions
        for node_id in node_ids:
            target = desired[node_id]
            # Find nearest free lane at this level
            offset = 0
            while True:
                for sign in ([0] if offset == 0 else [offset, -offset]):
                    candidate = target + sign
                    if candidate not in used_lanes[level_idx]:
                        lanes[node_id] = candidate
                        used_lanes[level_idx].add(candidate)
                        break
                else:
                    offset += 1
                    continue
                break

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
