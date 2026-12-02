# structural-editor: overview

| Stage | Model | Tools | Runs |
|---|---|---|---|
| `04_structural` | Opus | Read, Write | once, after the digest bundle |

**What it does.** Judges the book as a whole (repetition, unpaid promises, weight,
transitions, terminology, ordering) and writes specific per-chapter directives for the
line editors.

**Why it exists.** Someone has to see the whole book. It does so from digests, not
prose. This is the pipeline's main cost control: a 12-chapter bundle is about 4,000
tokens instead of about 50,000.

**What it never reads.** Chapter prose, briefs or sources. If a judgment needs prose,
it becomes a directive for the line editor, who sees that one chapter.

**Followed by.** `05_line_edit`, where each line editor applies its chapter's directives.

**KPIs it influences.** KPI 3 (promise coverage): `unpaid-promise` directives. KPI 4
(redundancy): `redundancy` directives. KPI 2 (length): `underweight` / `overweight`.
Its directive count is logged; zero directives on a 3+ chapter book triggers a warning,
since it usually means the stage didn't really run.

**In this folder:** [process](process.md) · [inputs and outputs](inputs-outputs.md) ·
definition: [`.claude/agents/structural-editor.md`](../../../.claude/agents/structural-editor.md)
