# asset-builder: inputs and outputs

## Reads

| Path | What |
|---|---|
| prompt prefix | book.yaml, style.md, glossary.md, chapter titles |
| prompt tail | `{"id": "fig-01", "kind": "diagram", "desc": "..."}` and its chapter's title |

## Writes

| Path | Format |
|---|---|
| `05_assets/fig-NN.svg` | Self-contained SVG 1.1, 600–900 px wide |
| `logs/09_figures.fig-NN.log` | One line: kind, dimensions, spec gaps |

## Minimal valid figure

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="600" height="340" viewBox="0 0 600 340"
     role="img" aria-label="Sample weekly spread">
  <title>Sample weekly spread: actions left, observations right</title>
  <rect x="10" y="10" width="285" height="320" fill="#fffdf6" stroke="#333" stroke-width="2"/>
  <text x="30" y="45" font-family="DejaVu Sans, Arial, sans-serif" font-size="18">Week 18 - Actions</text>
</svg>
```

## Checked by

`validate.py` KPI 1 sub-check `figures`: exists, non-empty, parses, no hard defects,
referenced in its chapter, no unrequested or orphan figure files.
