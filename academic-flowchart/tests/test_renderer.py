"""Test suite for the flowchart renderer.

Runs under pytest *or* standalone (`python tests/test_renderer.py`) so it works
even in environments without pytest installed.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

# Single source of truth for import path (works under pytest and standalone).
_SCRIPTS = str(Path(__file__).resolve().parents[1] / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

from flowchart_renderer.layout import compute_layout, route_edges
from flowchart_renderer.model import build_diagram_model
from flowchart_renderer.parser import parse_definition, parse_mermaid_endpoint
from flowchart_renderer.pipeline import render_flowchart
from flowchart_renderer.svg import font_stack, path_midpoint, render_svg
from flowchart_renderer.types import ExportOptions, FlowchartInput, RenderStyle

MERMAID = """
flowchart TD
    A[Start] --> B{Ready?}
    B -->|Yes| C[Process Data]
    B -.->|No| D[Retry]
    C ==> E((Done))
    D --> B
    subgraph S1["Core"]
        C
        E
    end
"""


def _build(source: str, fmt: str) -> object:
    inp = FlowchartInput(source=source, format=fmt, style=RenderStyle())
    return build_diagram_model(parse_definition(inp), inp)


def test_mermaid_node_shapes():
    assert parse_mermaid_endpoint("E((Done))") == ("E", "Done", "terminal")
    assert parse_mermaid_endpoint("F[[Sub]]") == ("F", "Sub", "component")
    assert parse_mermaid_endpoint("G[/IO/]") == ("G", "IO", "io")
    assert parse_mermaid_endpoint("H>Flag]") == ("H", "Flag", "process")
    assert parse_mermaid_endpoint("D[(DB)]") == ("D", "DB", "database")
    assert parse_mermaid_endpoint("K[A<br/>B]") == ("K", "A\nB", "process")


def test_mermaid_parse_structure():
    model = _build(MERMAID, "mermaid")
    ids = {n.id for n in model.nodes}
    assert ids == {"A", "B", "C", "D", "E"}
    assert model.style.direction == "TD"
    # dashed edge B-.->D preserved
    assert any(e.from_id == "B" and e.to_id == "D" and e.dashed for e in model.edges)
    # edge labels preserved
    assert any(e.label == "Yes" for e in model.edges)
    # subgraph captured
    assert model.groups and model.groups[0].label == "Core"
    # circle node kind correct (regression: used to keep stray parens)
    assert next(n for n in model.nodes if n.id == "E").kind == "terminal"


def test_outline_parse():
    model = _build("Step A\nStep B\nStep C", "outline")
    assert [n.label for n in model.nodes] == ["Step A", "Step B", "Step C"]
    assert len(model.edges) == 2


def test_json_parse():
    src = '{"nodes":[{"id":"x","label":"X"}],"edges":[],"direction":"LR"}'
    model = _build(src, "json")
    assert model.nodes[0].label == "X"
    assert model.style.direction == "LR"


def test_direction_precedence():
    src = "flowchart TD\n    A[a] --> B[b]"
    # explicit request overrides the direction embedded in the definition
    forced = FlowchartInput(source=src, format="mermaid", style=RenderStyle(direction="LR"))
    assert build_diagram_model(parse_definition(forced), forced).style.direction == "LR"
    # auto (no request) honours the embedded direction
    auto = FlowchartInput(source=src, format="mermaid", style=RenderStyle())
    assert build_diagram_model(parse_definition(auto), auto).style.direction == "TD"


def test_layout_no_overlap_and_levels():
    model = _build(MERMAID, "mermaid")
    layout = compute_layout(model)
    # every node positioned with a size
    assert all(n.width > 0 and n.height > 0 for n in layout.nodes)
    # canvas grew to fit content
    assert layout.export.width >= max(n.x + n.width for n in layout.nodes)
    # same-level nodes must not share an exact position (lane collision check)
    coords = [(round(n.x), round(n.y)) for n in layout.nodes]
    assert len(coords) == len(set(coords))


def test_cycle_does_not_collapse_levels():
    # D --> B closes a cycle; back-edge handling must keep distinct levels.
    model = _build(MERMAID, "mermaid")
    layout = compute_layout(model)
    ys = {n.id: n.y for n in layout.nodes}
    assert ys["A"] < ys["B"] < ys["C"]


def test_route_edges_modes():
    model = _build("A[a] --> B[b]", "mermaid")
    for mode in ("straight", "orthogonal", "curved"):
        model.style.edge_routing = mode
        routed = route_edges(compute_layout(model))
        assert routed.edges[0].path.startswith("M")
        if mode == "curved":
            assert "C" in routed.edges[0].path


def test_path_midpoint():
    # midpoint of a simple two-point horizontal segment
    assert path_midpoint("M 0 0 L 100 0") == (50.0, 0.0)


def test_render_svg_valid_and_escaped():
    model = _build('A[A & <b>] --> B((Done))', "mermaid")
    svg = render_svg(route_edges(compute_layout(model)))
    assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
    assert "&amp;" in svg and "&lt;b&gt;" in svg
    # circle label must not carry stray parentheses
    assert "(Done)" not in svg
    assert ">Done<" in svg


def test_monochrome_hatch():
    model = _build("A[(DB)] --> B[[Comp]]", "mermaid")
    model.style.theme = "monochrome"
    svg = render_svg(route_edges(compute_layout(model)))
    assert 'id="hatch"' in svg
    assert "url(#hatch)" in svg


def test_cjk_font_fallback():
    model = _build("A[开始] --> B[结束]", "mermaid")
    svg = render_svg(route_edges(compute_layout(model)))
    assert "开始" in svg
    assert "Noto Sans CJK SC" in svg  # fallback stack present


def test_pipeline_writes_svg():
    with tempfile.TemporaryDirectory() as tmp:
        base = str(Path(tmp) / "diagram")
        inp = FlowchartInput(
            source="A[Start] --> B[End]",
            format="mermaid",
            export=ExportOptions(basename=base),
        )
        result = render_flowchart(inp)
        assert Path(result.svg_path).exists()
        # PNG optional: either produced or a warning explains its absence
        assert result.png_path is not None or result.warnings


def test_yaml_optional():
    src = "nodes:\n  - {id: a, label: A}\nedges: []\n"
    inp = FlowchartInput(source=src, format="yaml")
    try:
        import yaml  # noqa: F401
    except ModuleNotFoundError:
        # graceful, actionable error when dependency missing
        try:
            parse_definition(inp)
        except ValueError as exc:
            assert "PyYAML" in str(exc)
            return
        raise AssertionError("expected ValueError without PyYAML")
    model = build_diagram_model(parse_definition(inp), inp)
    assert model.nodes[0].label == "A"


def test_subgraph_captures_edge_endpoints():
    src = 'flowchart TD\n    A[a] --> C[c]\n    subgraph S1["Core"]\n        C --> E[e]\n    end\n'
    model = _build(src, "mermaid")
    grp = next(g for g in model.groups if g.id == "S1")
    assert set(grp.node_ids) >= {"C", "E"}  # #1: both edge endpoints captured


def test_nested_subgraphs():
    src = (
        'flowchart TD\n'
        '    subgraph Outer["Outer"]\n'
        '        A[a] --> B[b]\n'
        '        subgraph Inner["Inner"]\n'
        '            B --> C[c]\n'
        '        end\n'
        '    end\n'
    )
    model = _build(src, "mermaid")
    ids = {g.id for g in model.groups}
    assert {"Outer", "Inner"} <= ids  # #3: nesting preserved
    inner = next(g for g in model.groups if g.id == "Inner")
    outer = next(g for g in model.groups if g.id == "Outer")
    assert set(inner.node_ids) >= {"B", "C"}
    assert set(outer.node_ids) >= {"A", "B", "C"}  # outer box contains inner members


def test_subgraph_header_variants():
    from flowchart_renderer.parser import _parse_subgraph_header as h
    assert h('subgraph S1["Core"]') == ("S1", "Core")  # #12
    assert h("subgraph S1[Core]") == ("S1", "Core")
    assert h("subgraph Data Pipeline")[1] == "Data Pipeline"  # bare label


def test_bezier_midpoint_ignores_control_points():
    # #4: control points at y=0, chord endpoints at y=100 -> label near chord
    assert path_midpoint("M 0 100 C 50 0, 50 0, 100 100")[1] == 100.0


def test_font_stack_quotes_primary():
    assert font_stack("Times New Roman").startswith("'Times New Roman',")  # #6


def test_hatch_follows_background():
    model = _build("A[(DB)] --> B[b]", "mermaid")
    model.style.theme = "monochrome"
    model.style.background = "#eeeeee"
    svg = render_svg(route_edges(compute_layout(model)))
    assert 'width="6" height="6" fill="#eeeeee"' in svg  # #5: hatch tile bg tracks page bg


def test_yaml_missing_keys():
    from flowchart_renderer.parser import parse_yaml_definition
    raised = False
    try:
        parse_yaml_definition("title: x\n")
    except ValueError as exc:  # #10 (or PyYAML missing in this env)
        raised = True
        assert "nodes" in str(exc) or "PyYAML" in str(exc)
    assert raised


def test_deep_chain_no_recursion_error():
    import json as _json
    n = 2000  # #2: iterative DFS must handle chains beyond the recursion limit
    nodes = [{"id": f"n{i}", "label": str(i)} for i in range(n)]
    edges = [{"id": f"e{i}", "from_id": f"n{i}", "to_id": f"n{i + 1}"} for i in range(n - 1)]
    model = _build(_json.dumps({"nodes": nodes, "edges": edges}), "json")
    assert len(compute_layout(model).nodes) == n  # no RecursionError


def test_back_edge_detection_and_levels():
    from flowchart_renderer.layout import find_back_edges
    model = _build("flowchart TD\n A[a]-->B[b]\n B-->C[c]\n C-->A\n", "mermaid")
    assert ("C", "A") in find_back_edges(model)  # #9 mechanism + #2
    ys = {n.id: n.y for n in compute_layout(model).nodes}
    assert ys["A"] < ys["B"] < ys["C"]


def _run_standalone() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for test in tests:
        try:
            test()
            print(f"PASS {test.__name__}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {test.__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_run_standalone())
