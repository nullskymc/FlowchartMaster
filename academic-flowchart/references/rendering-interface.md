# Rendering Interface

Use this interface when implementing custom flowchart rendering in TypeScript or Python. Mermaid is only one possible input definition; all inputs must be converted into the same internal diagram model before layout and SVG generation.

## Pipeline Contract

The renderer must keep these responsibilities separate:

- `parseDefinition`: read natural-language-derived structures, Mermaid definitions, JSON, YAML, or outline input into normalized raw elements.
- `buildDiagramModel`: convert raw elements into nodes, edges, groups, theme tokens, and export options.
- `computeLayout`: assign node and group positions without drawing SVG.
- `routeEdges`: calculate edge paths as straight, orthogonal, curved, or dashed routes.
- `renderSvg`: draw the final vector image from the laid-out model.
- `exportPng`: export the final SVG to PNG at the requested resolution.
- `renderFlowchart`: orchestrate the full pipeline and return output paths.

## Python Module Layout

The bundled Python implementation uses small modules so an agent can replace one block without rewriting the full renderer:

- `types.py`: dataclasses and type aliases.
- `parser.py`: `parse_definition` and input-format parsers.
- `model.py`: `build_diagram_model`.
- `layout.py`: `compute_layout`, `route_edges`, and layout helpers.
- `svg.py`: `render_svg` and SVG element helpers.
- `export.py`: `export_png`.
- `pipeline.py`: `render_flowchart`.
- `cli.py`: command-line argument parsing.

When extending the renderer, preserve these module boundaries. Add a new module only when the behavior is independently replaceable, such as a `dagre_layout.py` or `academic_theme.py` adapter.

## TypeScript Interface

```ts
export type DefinitionFormat = "natural" | "mermaid" | "json" | "yaml" | "outline";
export type LayoutDirection = "TD" | "LR";
export type EdgeRouting = "straight" | "orthogonal" | "curved";
export type NodeKind = "terminal" | "process" | "decision" | "database" | "io" | "component";

export interface FlowchartInput {
  source: string;
  format: DefinitionFormat;
  style?: Partial<RenderStyle>;
  export?: Partial<ExportOptions>;
}

export interface DiagramNode {
  id: string;
  label: string;
  kind: NodeKind;
  groupId?: string;
  styleClass?: string;
}

export interface DiagramEdge {
  id: string;
  from: string;
  to: string;
  label?: string;
  routing?: EdgeRouting;
  dashed?: boolean;
}

export interface DiagramGroup {
  id: string;
  label: string;
  nodeIds: string[];
}

export interface RenderStyle {
  direction: LayoutDirection;
  edgeRouting: EdgeRouting;
  fontFamily: string;
  fontSize: number;
  theme: "ieee" | "acm" | "nature" | "monochrome" | "springer" | "custom";
  background: string;
}

export interface ExportOptions {
  basename: string;
  width: number;
  height: number;
  scale: number;
}

export interface DiagramModel {
  nodes: DiagramNode[];
  edges: DiagramEdge[];
  groups: DiagramGroup[];
  style: RenderStyle;
  export: ExportOptions;
}

export interface PositionedNode extends DiagramNode {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface RoutedEdge extends DiagramEdge {
  path: string;
}

export interface LayoutModel extends DiagramModel {
  nodes: PositionedNode[];
  edges: RoutedEdge[];
}

export interface RenderResult {
  svgPath: string;
  pngPath: string | null;
  model: DiagramModel;
  warnings: string[];
}

export function parseDefinition(input: FlowchartInput): unknown;
export function buildDiagramModel(raw: unknown, input: FlowchartInput): DiagramModel;
export function computeLayout(model: DiagramModel): LayoutModel;
export function routeEdges(layout: LayoutModel): LayoutModel;
export function renderSvg(layout: LayoutModel): string;
export async function exportPng(svg: string, options: ExportOptions): Promise<string>;
export async function renderFlowchart(input: FlowchartInput): Promise<RenderResult>;
```

## Python Interface

```python
from dataclasses import dataclass, field
from typing import Any, Literal

DefinitionFormat = Literal["natural", "mermaid", "json", "yaml", "outline"]
LayoutDirection = Literal["TD", "LR"]
EdgeRouting = Literal["straight", "orthogonal", "curved"]
NodeKind = Literal["terminal", "process", "decision", "database", "io", "component"]


@dataclass
class RenderStyle:
    direction: LayoutDirection = "TD"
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
    kind: NodeKind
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


def parse_definition(input_data: FlowchartInput) -> Any:
    """解析输入定义，只负责提取结构，不负责绘图。"""
    raise NotImplementedError


def build_diagram_model(raw: Any, input_data: FlowchartInput) -> DiagramModel:
    """把原始结构转换为统一图模型，后续步骤只依赖该模型。"""
    raise NotImplementedError


def compute_layout(model: DiagramModel) -> LayoutModel:
    """计算节点坐标和尺寸，不生成 SVG。"""
    raise NotImplementedError


def route_edges(layout: LayoutModel) -> LayoutModel:
    """根据直线、直角线或曲线要求生成边路径。"""
    raise NotImplementedError


def render_svg(layout: LayoutModel) -> str:
    """从布局模型生成最终 SVG 字符串。"""
    raise NotImplementedError


def export_png(svg: str, options: ExportOptions) -> str:
    """从最终 SVG 导出 PNG，返回 PNG 文件路径。"""
    raise NotImplementedError


def render_flowchart(input_data: FlowchartInput) -> RenderResult:
    """串联完整渲染流程，返回 SVG 和 PNG 路径。"""
    raw = parse_definition(input_data)
    model = build_diagram_model(raw, input_data)
    layout = compute_layout(model)
    routed = route_edges(layout)
    svg = render_svg(routed)
    png_path = export_png(svg, input_data.export)
    return RenderResult(
        svg_path=f"{input_data.export.basename}.svg",
        png_path=png_path,
        model=model,
    )
```

## Implementation Rule

Choose one implementation language per renderer task. Do not mix TypeScript and Python in the same pipeline unless an existing project already has that split.
