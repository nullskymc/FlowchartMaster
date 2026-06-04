from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

DefinitionFormat = Literal["natural", "mermaid", "json", "yaml", "outline"]
LayoutDirection = Literal["TD", "LR"]
EdgeRouting = Literal["straight", "orthogonal", "curved"]
NodeKind = Literal["terminal", "process", "decision", "database", "io", "component"]


@dataclass
class RenderStyle:
    # None = auto: use the direction embedded in the definition, else "TD".
    direction: LayoutDirection | None = None
    edge_routing: EdgeRouting = "orthogonal"
    font_family: str = "Times New Roman"
    font_size: int = 14
    theme: str = "ieee"
    background: str = "#ffffff"


@dataclass
class ExportOptions:
    basename: str = "flowchart"
    width: int = 1600
    height: int = 1000
    scale: int = 2


@dataclass
class FlowchartInput:
    source: str
    format: DefinitionFormat
    style: RenderStyle = field(default_factory=RenderStyle)
    export: ExportOptions = field(default_factory=ExportOptions)


@dataclass
class DiagramNode:
    id: str
    label: str
    kind: NodeKind = "process"
    group_id: str | None = None
    style_class: str | None = None


@dataclass
class DiagramEdge:
    id: str
    from_id: str
    to_id: str
    label: str | None = None
    routing: EdgeRouting | None = None
    dashed: bool = False


@dataclass
class DiagramGroup:
    id: str
    label: str
    node_ids: list[str]


@dataclass
class DiagramModel:
    nodes: list[DiagramNode]
    edges: list[DiagramEdge]
    groups: list[DiagramGroup]
    style: RenderStyle
    export: ExportOptions


@dataclass
class PositionedNode(DiagramNode):
    x: float = 0
    y: float = 0
    width: float = 0
    height: float = 0


@dataclass
class RoutedEdge(DiagramEdge):
    path: str = ""


@dataclass
class LayoutModel(DiagramModel):
    nodes: list[PositionedNode]
    edges: list[RoutedEdge]


@dataclass
class RenderResult:
    svg_path: str
    png_path: str | None
    model: DiagramModel
    warnings: list[str] = field(default_factory=list)
