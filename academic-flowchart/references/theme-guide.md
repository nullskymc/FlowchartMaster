# Academic Flowchart Theme Guide

## Theme Defaults

- Use `ieee` for standard academic papers, grayscale submissions, and conservative reviewer expectations.
- Use `acm` for computing systems, software engineering, and presentation-oriented technical diagrams.
- Use `nature` for biological, environmental, medical, or interdisciplinary figures where visual softness helps readability.
- Use `monochrome` when the user mentions black-and-white printing, print compatibility, or strict grayscale constraints.
- Use `springer` for traditional journal diagrams where mixed Arial and Times styling is preferred.

## Layout Heuristics

- Use `TD` for algorithms, preprocessing pipelines, experimental protocols, and staged methods.
- Use `LR` for architectures, multi-agent systems, input-output flows, and cross-component communication.
- Use subgraphs for layers such as Data Acquisition, Preprocessing, Model Training, Inference, Evaluation, and Feedback.
- Keep each subgraph visually balanced. A subgraph with more than 6 nodes should usually be split or summarized.

## Line Routing

- Use straight lines for simple sequential flowcharts where minimal geometry is preferred.
- Use orthogonal or right-angle lines for architecture diagrams, systems diagrams, and dense multi-column layouts.
- Use curved lines only when the user asks for a softer visual style or when curves reduce edge collisions.
- Use dashed lines for optional, asynchronous, inferred, or feedback relationships.
- Keep arrow direction consistent with the main reading order. Avoid crossing edges when a layout change can remove them.

## Typography Controls

- Use Times New Roman or Latin Modern for formal academic figures unless the user specifies otherwise.
- Use Arial, Helvetica, or another clean sans-serif for software architecture and presentation-oriented diagrams.
- For Chinese labels, use an available CJK font fallback and verify that SVG text renders correctly before exporting PNG.
- Keep node text short and consistent. Move explanatory detail to a caption or legend when possible.

## SVG Post-Processing

- Treat Mermaid as an optional input definition only, not as the rendering backend.
- Build or parse an internal graph model before layout and SVG generation.
- Use custom SVG rendering for precise font, stroke, arrowhead, corner radius, spacing, line routing, and export-size requirements.
- Keep rendering deterministic. A script should transform a diagram model into SVG without changing the graph meaning.
- Export PNG only after the generated SVG has the final typography and geometry.

## Academic Quality Checklist

- Every node has a clear role: process, decision, data, terminal, or component.
- Decision branches are labeled when the condition is not obvious.
- Labels are short enough for a figure caption to carry the detailed explanation.
- The diagram avoids decorative complexity that does not encode information.
- The final output includes both SVG for publication editing and PNG for preview or submission systems.
- Customized lines, fonts, and colors match the user's explicit requirements.
