from __future__ import annotations

from dataclasses import replace
from typing import Any

from .types import DiagramEdge, DiagramGroup, DiagramModel, DiagramNode, FlowchartInput


def build_diagram_model(raw: Any, input_data: FlowchartInput) -> DiagramModel:
    """把原始结构转换为统一图模型，渲染器只依赖该模型。"""
    nodes: dict[str, DiagramNode] = {}
    edges: list[DiagramEdge] = []
    groups: list[DiagramGroup] = []
    style = input_data.style
    # Precedence: explicit request (style.direction) > embedded definition > default TD.
    chosen = style.direction if style.direction in {"TD", "LR"} else raw.get("direction")
    chosen = chosen if chosen in {"TD", "LR"} else "TD"
    if chosen != style.direction:
        style = replace(style, direction=chosen)

    for item in raw.get("nodes", []):
        node = DiagramNode(
            id=item["id"],
            label=item.get("label", item["id"]),
            kind=item.get("kind", "process"),
            group_id=item.get("group_id"),
        )
        nodes[node.id] = node

    for index, item in enumerate(raw.get("edges", []), start=1):
        from_id = item["from_id"]
        to_id = item["to_id"]
        nodes.setdefault(from_id, DiagramNode(id=from_id, label=from_id))
        nodes.setdefault(to_id, DiagramNode(id=to_id, label=to_id))
        edges.append(
            DiagramEdge(
                id=item.get("id", f"e{index}"),
                from_id=from_id,
                to_id=to_id,
                label=item.get("label"),
                routing=item.get("routing"),
                dashed=item.get("dashed", False),
            )
        )

    for item in raw.get("groups", []):
        groups.append(DiagramGroup(id=item["id"], label=item["label"], node_ids=item["node_ids"]))

    return DiagramModel(
        nodes=list(nodes.values()),
        edges=edges,
        groups=groups,
        style=style,
        export=input_data.export,
    )
