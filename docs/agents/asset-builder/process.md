# asset-builder: process

## Before (orchestrator)

1. `08_patch` is done.
2. `state.py pending --stage 09_figures` lists exhibit ids with no SVG yet. A book with
   no exhibits has nothing pending, and the stage closes without tokens.
3. For each, `prompt.py --agent asset-builder --item fig-NN` builds the prompt: shared
   prefix, the exhibit spec, and the title of its chapter.
4. All pending figures are dispatched in one message (parallel).

## Inside the agent

1. Hand-write SVG 1.1 with explicit `width`, `height`, `viewBox`, `role="img"`,
   `aria-label` and a `<title>`.
2. Keep it self-contained: no external images, fonts, CSS, scripts, `foreignObject` or filters.
3. Monochrome plus at most one accent; readable in greyscale; text ≥ 13px; lines ≥ 1.5px.
4. Use glossary terms as labels. For a chart, plot only numbers given in `desc`, never
   invented data.
5. Check the file parses with an SVG root and `viewBox` (one `python -c` command); fix
   until it prints `ok`.
6. Write a log line.

## After (orchestrator)

1. `state.py pending` again; one re-dispatch for missing figures, then `failed`.
2. Mark `done` with tokens.

## Hard defects (block the build via KPI 1)

Unparseable XML · no `viewBox` · `<image>`, `<script>` or `<foreignObject>` · any
external reference.
