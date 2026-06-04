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
        return parse_yaml_definition(input_data.source)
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
        # Skip Mermaid styling directives and subgraph delimiters
        if line.startswith(("classDef ", "class ", "style ", "linkStyle ")):
            continue
        if line in ("end",) or line.startswith(("subgraph ", "direction ")):
            continue
        header = re.match(r"^(flowchart|graph)\s+(TD|LR|BT|RL|TB)$", line)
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

    groups = _extract_mermaid_subgraphs(source)
    return {"nodes": list(nodes.values()), "edges": edges, "groups": groups, "direction": direction}


def _parse_subgraph_header(line: str) -> tuple[str, str]:
    """Parse `subgraph ID["Title"]`, `subgraph ID[Title]`, or bare `subgraph Title`."""
    bracketed = re.match(r"subgraph\s+(\w+)\s*\[(.*)\]\s*$", line)
    if bracketed:
        sid = bracketed.group(1)
        label = bracketed.group(2).strip().strip('"').strip() or sid
        return sid, label
    bare = re.match(r"subgraph\s+(.+?)\s*$", line)
    raw = bare.group(1).strip().strip('"') if bare else ""
    sid = re.sub(r"\W+", "_", raw).strip("_") or "sg"
    return sid, (raw or sid)


def _line_node_ids(line: str) -> list[str]:
    """All node IDs referenced on a Mermaid line (both endpoints of an edge)."""
    if line.startswith("direction "):
        return []
    edge = _parse_mermaid_edge(line)
    if edge is not None:
        return [edge["from"][0], edge["to"][0]]
    return [parse_mermaid_endpoint(line)[0]]


def _extract_mermaid_subgraphs(source: str) -> list[dict[str, Any]]:
    """Pre-scan Mermaid source for nested subgraph … end blocks.

    Uses a stack so nested subgraphs are preserved, and collects every node ID
    on each member line (including both endpoints of inline edges). A member of
    an inner subgraph is also counted in every enclosing subgraph so outer
    bounding boxes contain inner nodes.
    """
    groups: list[dict[str, Any]] = []
    stack: list[dict[str, Any]] = []
    skip = ("classDef ", "class ", "style ", "linkStyle ")

    for raw_line in source.splitlines():
        line = raw_line.strip().rstrip(";")
        if line.startswith("subgraph "):
            sid, label = _parse_subgraph_header(line)
            stack.append({"id": sid, "label": label, "node_ids": []})
            continue
        if line == "end":
            if stack:
                group = stack.pop()
                if group["node_ids"]:
                    groups.insert(0, group)  # outer first so it draws behind inner
            continue
        if not stack or not line or line.startswith(skip):
            continue
        for node_id in _line_node_ids(line):
            for frame in stack:  # add to this and all enclosing subgraphs
                if node_id not in frame["node_ids"]:
                    frame["node_ids"].append(node_id)

    return groups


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


def parse_yaml_definition(source: str) -> dict[str, Any]:
    try:
        import yaml  # type: ignore
    except ModuleNotFoundError as exc:  # pragma: no cover - depends on env
        raise ValueError("YAML format requires PyYAML. Install with: pip install pyyaml") from exc
    data = yaml.safe_load(source)
    if not isinstance(data, dict):
        raise ValueError("YAML definition must be a mapping with nodes/edges keys.")
    if "nodes" not in data and "edges" not in data:
        raise ValueError("YAML definition must contain at least a 'nodes' or 'edges' key.")
    return data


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
    # Order matters: multi-delimiter shapes must be tested before single ones
    # (e.g. ((x)) before (x), [[x]] / [/x/] before [x]).
    patterns: list[tuple[str, NodeKind]] = [
        (r"^\{\s*(.*?)\s*\}$", "decision"),        # {x}  decision
        (r"^\(\(\s*(.*?)\s*\)\)$", "terminal"),    # ((x)) circle
        (r"^\(\[\s*(.*?)\s*\]\)$", "terminal"),    # ([x]) stadium
        (r"^\[\(\s*(.*?)\s*\)\]$", "database"),    # [(x)] cylinder
        (r"^\[\[\s*(.*?)\s*\]\]$", "component"),   # [[x]] subroutine
        (r"^\[/\s*(.*?)\s*/\]$", "io"),            # [/x/] parallelogram
        (r"^\[\\\s*(.*?)\s*\\\]$", "io"),          # [\x\] parallelogram
        (r"^>\s*(.*?)\s*\]$", "process"),          # >x]  asymmetric flag
        (r"^\[\s*(.*?)\s*\]$", "process"),         # [x]  rectangle
        (r"^\(\s*(.*?)\s*\)$", "terminal"),        # (x)  rounded
    ]
    for pattern, node_kind in patterns:
        shape_match = re.match(pattern, shape)
        if shape_match:
            label = shape_match.group(1) or node_id
            kind = node_kind
            break
    label = re.sub(r"<br\s*/?>", "\n", label)
    return node_id, label, kind
