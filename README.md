# FlowchartMaster

Academic flowchart rendering toolkit — turn natural language descriptions or Mermaid definitions into publication-ready SVG and PNG diagrams.

## Features

- **5 academic themes**: `ieee` (grayscale, default), `acm` (blue), `nature` (warm), `monochrome` (B&amp;W), `springer` (classic)
- **6 node kinds**: terminal, process, decision, database, io, component — each with distinct shapes
- **3 edge routing modes**: straight, orthogonal (right-angle), curved
- **Multi-format input**: Mermaid DSL, JSON, plain-text outline, natural language (via LLM preprocessing)
- **High-DPI PNG export**: auto-detects cairosvg → rsvg-convert → inkscape → magick
- **Composable pipeline**: swap layout, renderer, or parser modules independently

## Quick Start

```bash
# Install PNG export dependency (optional)
python3 -m pip install -r academic-flowchart/requirements.txt

# Render from Mermaid
python3 academic-flowchart/scripts/render_flowchart.py diagram.mmd \
  --format mermaid --theme ieee --basename output

# Render from JSON
python3 academic-flowchart/scripts/render_flowchart.py diagram.json \
  --format json --theme acm --direction LR --basename output

# Render from plain-text outline
python3 academic-flowchart/scripts/render_flowchart.py steps.txt \
  --format outline --basename output
```

## Input Formats

### Mermaid

```mermaid
flowchart TD
    A[Start] --> B{Ready?}
    B -->|Yes| C[Process]
    B -.->|No| D[Retry]
    C ==> E((Done))
```

### JSON

```json
{
  "nodes": [
    {"id": "n1", "label": "Start", "kind": "terminal"},
    {"id": "n2", "label": "Process", "kind": "process"},
    {"id": "n3", "label": "Done", "kind": "terminal"}
  ],
  "edges": [
    {"from_id": "n1", "to_id": "n2"},
    {"from_id": "n2", "to_id": "n3", "label": "ok", "dashed": true}
  ],
  "direction": "TD"
}
```

### Outline (plain text)

```
Step 1: Data Collection
Step 2: Preprocessing
Step 3: Model Training
Step 4: Evaluation
```

## Themes

| Theme | Style | Use Case |
|---|---|---|
| `ieee` | Grayscale, Times New Roman | Standard academic papers |
| `acm` | Sans-serif, deep blue | Computing / software engineering |
| `nature` | Serif, low saturation | Biology / medical / interdisciplinary |
| `monochrome` | Pure B&amp;W, hatch patterns | Print-only publications |
| `springer` | Arial + Times, classic | Traditional journals |

## Project Structure

```
FlowchartMaster/
├── README.md
├── skill_prompt.md                  # Skill definition (role, SOP, guidelines)
├── academic-flowchart/
│   ├── SKILL.md                     # Detailed skill specification
│   ├── requirements.txt             # Python dependency (cairosvg)
│   ├── agents/                      # Agent interface config
│   ├── references/
│   │   ├── rendering-interface.md   # Pipeline API contract (TS + Python)
│   │   └── theme-guide.md           # Theme & layout guidelines
│   └── scripts/
│       ├── render_flowchart.py      # CLI entry point
│       ├── check_png_export.py      # PNG toolchain probe
│       ├── setup_png_export.py      # Venv + dependency installer
│       └── flowchart_renderer/
│           ├── types.py             # Dataclasses & type contracts
│           ├── parser.py            # Input parsing (Mermaid/JSON/outline)
│           ├── model.py             # Raw structure → diagram model
│           ├── layout.py            # Node positioning & edge routing
│           ├── svg.py               # SVG generation
│           ├── themes.py            # Theme colour palettes
│           ├── export.py            # PNG export adapters
│           ├── pipeline.py          # Full pipeline orchestration
│           ├── cli.py               # Argument parsing
│           └── __init__.py          # Public API
└── examples/
    ├── login_flowchart.svg
    ├── login_flowchart_skill_run.svg
    ├── login_flowchart_png_check.svg
    └── login_flowchart_png_check.png
```

## Pipeline

```
Input (Mermaid / JSON / outline)
  → parse_definition()
  → build_diagram_model()
  → compute_layout()
  → route_edges()
  → render_svg()
  → export_png()
```

Each stage is an independently replaceable module — swap `layout.py` for a DAGRE engine or `svg.py` for a canvas renderer without touching the rest.

## CLI Reference

```
python3 academic-flowchart/scripts/render_flowchart.py [input] [options]

Options:
  --text TEXT        Inline definition text (instead of file)
  --format FORMAT    natural | mermaid | json | yaml | outline (default: outline)
  --theme THEME      ieee | acm | nature | monochrome | springer (default: ieee)
  --direction DIR    TD | LR (overrides direction in the definition; default: auto, else TD)
  --routing ROUTE    straight | orthogonal | curved (default: orthogonal)
  --font FONT        Font family (default: Times New Roman)
  --basename NAME    Output filename prefix (default: flowchart)
  --width W          Canvas width (default: 1600)
  --height H         Canvas height (default: 1000)
  --scale N          PNG scale factor (default: 2)
  --require-png      Fail if PNG export is unavailable
```

## Requirements

- Python 3.10+
- For PNG export: `cairosvg` (or `rsvg-convert`, `inkscape`, or ImageMagick)

```bash
# Quick PNG setup
python3 academic-flowchart/scripts/setup_png_export.py
```
