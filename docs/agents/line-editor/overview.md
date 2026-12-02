# line-editor: overview

| Stage | Model | Tools | Runs |
|---|---|---|---|
| `05_line_edit` | Sonnet | Read, Write | N times in parallel, one per chapter |

**What it does.** Rewrites one drafted chapter in a single pass: applies its structural
directives, does the line edit, and does the voice pass against `style.md`.

**Why it exists.** Merging structure, line and voice into one rewrite means one read of
the chapter instead of three. There is deliberately no separate voice editor.

**What it never sees.** Other chapters, the outline, the digests or the sources. It is
the only agent that reads prose, and only one chapter.

**Followed by.** `06_claims` (`extract_claims.py`) on the edited chapters.

**KPIs it influences.** KPI 5 (prose texture) and KPI 6 (AI-tell density) most of all:
it rewrites banned patterns rather than annotating them. Also KPI 4 (applying
redundancy directives) and KPI 2 (keeping length within ±10%).

**In this folder:** [process](process.md) · [inputs and outputs](inputs-outputs.md) ·
definition: [`.claude/agents/line-editor.md`](../../../.claude/agents/line-editor.md)
