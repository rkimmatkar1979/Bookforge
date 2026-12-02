# architect: overview

| Stage | Model | Tools | Runs |
|---|---|---|---|
| `01_architect` | Opus | Read, Write | once, after gate 1 |

**What it does.** Designs the whole book: the outline (chapters, theses, takeaways, word
targets, sources, figures, non-overlap rules), one self-contained brief per chapter, the
style guide with its machine-read banned-pattern list, and the glossary.

**Why it exists.** The outline is the highest-leverage artifact in the pipeline. Every
later agent works from it without seeing the whole book, so mistakes here are
multiplied by every chapter.

**What it never does.** Write chapter prose, or ask questions. Open decisions are written
as `OPEN:` lines at the top of `style.md`, where gate 2 shows them.

**Followed by.** [Gate 2](../../pipeline/02-gates.md), where you approve or edit its files.

**KPIs it influences.**
- KPI 2 (length): word targets must sum to `words_total` ±5%.
- KPI 3 (promise coverage): `promise_parts` and each chapter's `serves`.
- KPI 4 (redundancy): `must_not_repeat` rules.
- KPI 5 and 6 (texture, AI tells): the rhythm rules and banned patterns in `style.md`.

**In this folder:** [process](process.md) · [inputs and outputs](inputs-outputs.md) ·
definition: [`.claude/agents/architect.md`](../../../.claude/agents/architect.md)
