# chapter-writer: overview

| Stage | Model | Tools | Runs |
|---|---|---|---|
| `02_draft` | Sonnet | Read, Write | N times in parallel, one per chapter |

**What it does.** Drafts one chapter from its own brief and writes a compact digest of
it (max 300 words) for the stages that reason about the whole book.

**Why it exists.** Drafting is the bulk of the writing. Running one instance per chapter
in parallel is fast, and giving each instance only its own brief keeps context small
and stops chapters bleeding into each other.

**What it never sees.** Other briefs, other drafts, the full outline, or the digests.
It gets only the one-line titles of other chapters, for cross-reference links.

**Followed by.** `03_digest` (`digest_bundle.py`) bundles all digests.

**KPIs it influences.** KPI 2 (length): hitting `words_target`. KPI 4 (redundancy):
not re-explaining other chapters. KPI 5 and 6 (texture, AI tells): following
`style.md`. KPI 7 (hallucination): no invented facts.

**In this folder:** [process](process.md) · [inputs and outputs](inputs-outputs.md) ·
definition: [`.claude/agents/chapter-writer.md`](../../../.claude/agents/chapter-writer.md)
