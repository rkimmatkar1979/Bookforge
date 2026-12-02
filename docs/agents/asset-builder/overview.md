# asset-builder: overview

| Stage | Model | Tools | Runs |
|---|---|---|---|
| `09_figures` | Sonnet | Read, Write, Bash | in parallel, one per figure |

**What it does.** Draws one figure (diagram, chart, table, checklist or illustration) as
a clean, self-contained SVG from its exhibit spec in the outline.

**Why it exists.** Figures were planned by the architect and referenced by the writers
as `![fig-NN](../05_assets/fig-NN.svg)`; this stage makes those files real.

**What it never sees.** Chapter prose or other figures. Only its exhibit spec.

**Followed by.** `10_assemble`, which captions each figure from its exhibit `desc`.

**KPIs it influences.** KPI 1 (build integrity): a figure that is missing, empty,
unparseable, unreferenced, or has a hard SVG defect blocks the build. Style rules (text
≥ 13px, one accent colour, a `<title>`) are its own responsibility; the validator only
counts them.

**In this folder:** [process](process.md) · [inputs and outputs](inputs-outputs.md) ·
definition: [`.claude/agents/asset-builder.md`](../../../.claude/agents/asset-builder.md)
