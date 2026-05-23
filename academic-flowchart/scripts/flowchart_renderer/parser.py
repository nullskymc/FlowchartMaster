from __future__ import annotations

import json
import re
from typing import Any

from .types import FlowchartInput, NodeKind


def parse_definition(input_data: FlowchartInput) -> Any:
    """解析输入定义，只提取结构，不调用 Mermaid 渲染。"""
    if input_data.format == "json":
        return json.loads(input_data.source)
    if input_data.format == "mermaid":
        return parse_mermaid_definition(input_data.source)
    if input_data.format == "yaml":
        raise ValueError(
            "YAML format requires PyYAML. Install with: pip install pyyaml"
        )
    # "natural" format relies on the calling agent to pre-convert NL into structured
    # definitions (JSON or outline) before reaching the parser.  Falling through to
    # outline is intentional for plain bullet lists that happen to be tagged "natural".
    return parse_outline_definition(input_data.source)


def parse_mermaid_definition(source: str) -> dict[str, Any]:
    nodes: dict[str, dict[str, str]] = {}
    edges: list[dict[str, str]] = []
    direction = "TD"
    edge_index = 1

    for raw_line in source.splitlines():
        line = raw_line.strip().rstrip(";")
        if not line or line.startswith("%%"):
            continue
        header = re.match(r"^(flowchart|graph)\s+(TD|LR|BT|RL)$", line)
        if header:
            direction = "LR" if header.group(2) in {"LR", "RL"} else "TD"
            continue
        edge_result = _parse_mermaid_edge(line)
        if edge_result is None:
            parse_mermaid_node(line, nodes)
            continue
        from_id, from_label, from_kind = edge_result["from"]
        to_id, to_label, to_kind = edge_result["to"]
        nodes.setdefault(from_id, {"id": from_id, "label": from_label, "kind": from_kind})
        nodes.setdefault(to_id, {"id": to_id, "label": to_label, "kind": to_kind})
        edge_data: dict[str, Any] = {
            "id": f"e{edge_index}",
            "from_id": from_id,
            "to_id": to_id,
            "label": edge_result.get("label") or "",
        }
        if edge_result.get("dashed"):
            edge_data["dashed"] = True
        edges.append(edge_data)
        edge_index += 1

    return {"nodes": list(nodes.values()), "edges": edges, "groups": [], "direction": direction}


def _parse_mermaid_edge(line: str) -> dict[str, Any] | None:
    """Try to parse a Mermaid edge definition. Returns None if line is not an edge.

    Supports: -->, -.->, ==>, and label variants (|text| and -- text -->).
    """
    # (pattern, dashed, group_indices: from, label, to)
    patterns: list[tuple[str, bool, tuple[int, int | None, int]]] = [
        # Dashed with text label: A -. text .-> B
        (r"^(.+?)\s*-\.\s+(.+?)\s+\.->\s*(.+)$", True, (1, 2, 3)),
        # Dashed with pipe label: A -.->|text| B
        (r"^(.+?)\s*-\.->\s*\|([^|]+)\|\s*(.+)$", True, (1, 2, 3)),
        # Plain dashed: A -.-> B
        (r"^(.+?)\s*-\.->\s*(.+)$", True, (1, None, 2)),
        # Thick with text label: A == text ==> B
        (r"^(.+?)\s*==\s+(.+?)\s+==>\s*(.+)$", False, (1, 2, 3)),
        # Thick with pipe label: A ==>|text| B
        (r"^(.+?)\s*==>\s*\|([^|]+)\|\s*(.+)$", False, (1, 2, 3)),
        # Plain thick: A ==> B
        (r"^(.+?)\s*==>\s*(.+)$", False, (1, None, 2)),
        # Solid with text label: A -- text --> B
        (r"^(.+?)\s*--\s+(.+?)\s+-->\s*(.+)$", False, (1, 2, 3)),
        # Solid with pipe label: A -->|text| B
        (r"^(.+?)\s*-->\s*\|([^|]+)\|\s*(.+)$", False, (1, 2, 3)),
        # Plain solid: A --> B
        (r"^(.+?)\s*-->\s*(.+)$", False, (1, None, 2)),
    ]
    for pattern, dashed, groups in patterns:
        match = re.match(pattern, line)
        if not match:
            continue
        from_id, from_label, from_kind = parse_mermaid_endpoint(match.group(groups[0]))
        to_id, to_label, to_kind = parse_mermaid_endpoint(match.group(groups[2]))
        result: dict[str, Any] = {
            "from": (from_id, from_label, from_kind),
            "to": (to_id, to_label, to_kind),
            "dashed": dashed,
        }
        label_group = groups[1]
        if label_group is not None:
            label = match.group(label_group).strip()
            if label:
                result["label"] = label
        return result
    return None


def parse_outline_definition(source: str) -> dict[str, Any]:
    labels = [line.strip("-*0123456789. \t") for line in source.splitlines() if line.strip()]
    nodes = [{"id": f"n{index}", "label": label, "kind": "process"} for index, label in enumerate(labels, start=1)]
    edges = [
        {"id": f"e{index}", "from_id": f"n{index}", "to_id": f"n{index + 1}"}
        for index in range(1, len(nodes))
    ]
    return {"nodes": nodes, "edges": edges, "groups": []}


def parse_mermaid_node(line: str, nodes: dict[str, dict[str, str]]) -> None:
    node_id, label, kind = parse_mermaid_endpoint(line)
    nodes.setdefault(node_id, {"id": node_id, "label": label, "kind": kind})


def parse_mermaid_endpoint(endpoint: str) -> tuple[str, str, NodeKind]:
    endpoint = endpoint.strip()
    match = re.match(r"^([A-Za-z0-9_]+)(.*)$", endpoint)
    if not match:
        safe_id = re.sub(r"\W+", "_", endpoint).strip("_") or "node"
        return safe_id, endpoint, "process"
    node_id = match.group(1)
    shape = match.group(2).strip()
    label = node_id
    kind: NodeKind = "process"
    patterns: list[tuple[str, NodeKind]] = [
        (r"^\{\s*(.*?)\s*\}$", "decision"),
        (r"^\[\(\s*(.*?)\s*\)\]$", "database"),
        (r"^\(\[\s*(.*?)\s*\]\)$", "terminal"),
        (r"^\[\s*(.*?)\s*\]$", "process"),
        (r"^\(\s*(.*?)\s*\)$", "terminal"),
    ]
    for pattern, node_kind in patterns:
        shape_match = re.match(pattern, shape)
        if shape_match:
            label = shape_match.group(1) or node_id
            kind = node_kind
            break
    return node_id, label.replace("<br>", "\n"), kind
