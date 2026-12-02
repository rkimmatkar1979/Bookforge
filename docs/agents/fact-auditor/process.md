# fact-auditor: process

## Before (orchestrator)

1. `06_claims` is done: `extract_claims.py` has written `07_qa/claims.csv`.
2. `prompt.py --agent fact-auditor` builds the prompt (book.yaml prefix plus paths).
3. One Task is dispatched.

## Inside the agent

1. Read `claims.csv`. Many rows aren't real claims (the extractor is deliberately
   greedy): mark those `not-a-claim` and spend no searches on them.
2. For each real claim, try independent confirmation first (WebSearch/WebFetch).
3. If none exists but the cited `00_input/` document says it: `source-faithful`, with why.
4. Otherwise choose `unverified`, `needs-hedge`, `false` or `unverifiable-remove`.
5. Any claim on a `forbidden_claims` topic: `unverifiable-remove`, `note: forbidden topic: …`.
6. For every `needs-hedge`, `false` and `unverifiable-remove` row, write exactly one patch:
   `find` copied exactly from the sentence and unique in the chapter; `replace` keeps
   the grammar intact, in the book's voice.
7. Write `[]` if nothing needs patching, plus a log line with verdict counts.

## After (orchestrator)

1. `check.py --slug S audit` checks that every claim id has a legal verdict (the old
   `verified` is rejected), the columns are right, patches are schema-valid, and patches
   exist if any claim needs one.
2. One retry on failure, then `failed`.
3. Mark `done` with tokens. Then `apply_patches.py` runs.

## When it goes wrong

| Symptom | Fix |
|---|---|
| `apply_patches.py` aborts: find string absent or ambiguous | Re-run the audit (reset from `07_fact_audit`); the find must be copied exactly and be unique |
| KPI 7 broad rate high | Sources too thin: add sources, or have the architect narrow claims |
