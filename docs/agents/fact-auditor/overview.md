# fact-auditor: overview

| Stage | Model | Tools | Runs |
|---|---|---|---|
| `07_fact_audit` | Sonnet | Read, Write, WebSearch, WebFetch | once, after claim extraction |

**What it does.** Gives every extracted claim a verdict and writes exact find/replace
patches for claims that must be hedged, corrected or removed.

**Why it exists.** A book for sale can't carry invented statistics or false facts. The
auditor works from a claims table, not the manuscript, so its context stays small.

**Faithfulness vs truth.** Agreeing with your own `00_input/` documents is not proof:
those documents produced the claim. So it records `source-faithful` and
`externally-verified` separately. Only the second protects you from a wrong source.

**What it never reads.** `03_draft/`, `04_edited/` or `06_build/`.

**Followed by.** `08_patch` (`apply_patches.py`) applies its patches all-or-nothing.

**KPIs it influences.** KPI 7 (hallucination rate): verdicts feed the broad and strict
rates and the verified split. Any claim on a `forbidden_claims` topic is removed
regardless of truth.

**In this folder:** [process](process.md) · [inputs and outputs](inputs-outputs.md) ·
definition: [`.claude/agents/fact-auditor.md`](../../../.claude/agents/fact-auditor.md)
