# validate.py (stage 12_validate)

**Does.** Scores the built book on the [10 KPIs](../../KPIS.md). Writes
`07_qa/validation.json` and the scorecard `07_qa/metrics.json`. Exits 1 if any
**blocking floor** fails, which starts the [repair loop](../agents/repair/process.md).

## Process

1. Evaluate each KPI in order; each reports `floor_ok`, `target_ok`, values and detail.
2. Floor failures of blocking KPIs go to `blocking_failures` (with the files to fix);
   other floor failures and target misses go to `warnings`.
3. Write `validation.json` and `metrics.json`.

## The KPIs it runs

| KPI | Blocks? | Checks |
|---|---|---|
| 1 Build integrity | yes | 12 sub-checks: epubcheck, PDF geometry, fonts, empty pages, links (incl. cited sources, dead URLs), footnotes, figures, hard formatting, placeholders, leakage, cover renders*, cover legible* |
| 2 Length | yes | total ±10%, chapters ≥ 75%; warns on drift |
| 3 Promise | yes | every promise part served; target 65% key-term evidence |
| 4 Redundancy | yes | chapter pair Jaccard < 0.18, paragraph repeats ≤ 5%; glossary variants |
| 5 Texture | warns | per chapter ≥ 3/4 of: sentence SD ≥ 6, Flesch 50–70, MATTR(100) ≥ 0.70, top opener ≤ 20% |
| 6 AI tells | warns | ≤ 2.0 hits / 1k words; per-pattern caps from style.md |
| 7 Hallucination | yes / warns | false claims left = 0 (blocks); broad ≤ 2.0 / 1k; extraction ≥ 3 / 1k |
| 8 Source overlap | warns | verbatim run < 25 words, chapter share < 10% |
| 9 Cost | reports | tokens and $ from state.json; floor enforced at packaging |
| 10 Human edits | reports | outline and prose edit rates |

\* The cover checks are "n/a" at stage 12 (the cover doesn't exist yet). `package.py`
re-runs validation with them required.

## Run

```
python scripts/validate.py --slug S
python scripts/validate.py --slug S --cover               # require the cover checks
python scripts/validate.py --slug S --skip epubcheck,pdf  # tests only
```

`BOOKFORGE_OFFLINE=1` skips fetching footnote URLs. epubcheck is downloaded once into
`.cache/` and needs Java. All thresholds are in `scripts/lib/metrics.py`.
