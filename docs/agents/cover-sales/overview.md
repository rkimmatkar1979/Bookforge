# cover-sales: overview

| Stage | Model | Tools | Runs |
|---|---|---|---|
| `13_cover_sales` | Opus | Read, Write | twice: `create`, then `thumb-check` |

**What it does.** Designs a typographic cover as layered SVG, writes the Gumroad sales
page and a pricing proposal, and for `tier: premium` creates bonus worksheets and
checklists. In a second pass it reads the 150px cover thumbnail and records whether the
title and author are legible.

**Why it exists.** A sellable bundle needs a cover that works as a tiny store thumbnail
and copy that honestly describes what's inside.

**What it never reads.** Chapter prose. It works from the digest bundle, outline and
positioning.

**Followed by.** [Gate 3](../../pipeline/02-gates.md), the final read.

**KPIs it influences.** KPI 1 (build integrity): the cover must render at three sizes
and be judged legible at 150px, checked when packaging. Sales copy must avoid every
`forbidden_claims` topic and invented testimonials or numbers.

**In this folder:** [process](process.md) · [inputs and outputs](inputs-outputs.md) ·
definition: [`.claude/agents/cover-sales.md`](../../../.claude/agents/cover-sales.md)
