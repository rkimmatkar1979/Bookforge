# cover-sales: process

## Before (orchestrator)

1. `12_validate` passed.
2. `prompt.py --agent cover-sales` (mode `create`) builds the prompt: book.yaml prefix
   plus paths to positioning, the digest bundle and the outline.

## The sequence

1. **create** (agent):
   - `cover_source/cover.svg`, 1600×2560, typographic only, built as named layers
     (`layer-background`, `layer-ornament`, `layer-title`, `layer-subtitle`, `layer-author`).
     Title type ≥ 180px tall, ≤ 4 words per line, high contrast, 80px clear of the edges.
   - `sales_page.md`: headline, the problem, what the book gives you, what's inside
     (chapter + one line of value), who it's for, who it's not for, what's in the bundle,
     author note, FAQ (4–6), guarantee.
   - `pricing.md`: 2–3 tiers with prices and a rationale.
   - Premium only: 2–4 bonus files in `06_build/bonuses/`.
2. **render** (orchestrator): `python scripts/render_cover.py --slug S` → `cover.png`
   (1600×2560), `cover@2x.png` (3200×5120), `cover-thumb-150.png` (150×240).
3. **thumb-check** (agent, `--item thumb-check`): reads the thumbnail and writes
   `cover_source/thumb_check.json` `{"legible": true|false, "notes": "..."}`. If not
   legible, it rewrites `cover.svg`.
4. If it wrote `legible: false`: render again and run thumb-check once more (no third pass).
5. `check.py --slug S cover`: cover SVG, sales sections, pricing, thumbnail verdict
   legible, bonuses present for premium.
6. Mark `done` with the tokens of both passes. Gate 3 opens.

## When it goes wrong

| Symptom | Fix |
|---|---|
| Thumbnail still illegible after the redraw | `check.py cover` fails; `reset --from 13_cover_sales`, or edit the title wording in book.yaml |
| Sales page missing a section | `check.py cover` names it; the agent is retried once |
