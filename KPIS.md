# BookForge KPIs

Ten metrics. Each has a **Floor** (the book does not ship below this) and a
**Target** (what a good book looks like). Thresholds live in `scripts/lib/metrics.py`
(chapter-pair Jaccard in `scripts/validate.py`); results land in `07_qa/metrics.json`, one scorecard per build.

**Status** ✅ built and tested (all ten as of this version)

---

## Scorecard

| # | KPI | Floor (blocks) | Target | Status |
|---|---|---|---|---|
| 1 | Build integrity | 100% of 12 checks pass | — (binary) | ✅ |
| 2 | Length discipline | Total ±10%, no chapter < 75% | Total ±5%, no chapter < 90% | ✅ |
| 3 | Promise coverage | 100% of promise parts served | + ≥ 65% key-term evidence | ✅ |
| 4 | Redundancy index | Max chapter pair < 0.18 | < 0.10, para repeats ≤ 2% | ✅ |
| 5 | Prose texture score | ≥ 3 of 4 sub-checks pass | 4 of 4 | ✅ |
| 6 | AI-tell density | ≤ 2.0 hits / 1k words | ≤ 0.5 / 1k | ✅ |
| 7 | Hallucination rate | Broad ≤ 2.0 / 1k, strict = 0 | Broad ≤ 1.0 / 1k | ✅ |
| 8 | Source overlap | Longest run < 25 words | < 15 words, chapter < 5% | ✅ |
| 9 | Cost per book | ≤ 700k tokens | ≤ 450k tokens, < $5 | ✅ |
| 10 | Human edit rate | Report only | < 10% outline, < 3% prose by book 5 | ✅ |

---

## 1 — Build integrity · Block · binary

One composite gate covering every check that must always be zero. Any single
failure blocks; there is no partial credit and no tuning.

Rolls up: epubcheck errors · PDF page geometry (±1.5pt) · fonts embedded · empty
pages · link and TOC integrity · footnote integrity · figure integrity (exists,
parses, referenced) · hard formatting defects (raw HTML, multiple H1, skipped
heading levels) · placeholders (`{{`, `TODO`, `TKTK`, `[insert`) · prompt and AI
artifact leakage ("As an AI", "Here's the chapter", prefix tags) · cover renders at
all three sizes · cover thumbnail legible at 150px.

**Floor: 12/12.** No target — this is a precondition, not an ambition.

> **Must do before trusting this:** run the §9.5 seeded-defect tests. A validator
> that has only ever returned green is untested. Seed a duplicated chapter, a
> dangling figure reference, a stray `TODO` and an orphan footnote, confirm each
> exits non-zero, and keep all four as permanent cases in `tests/test_scripts.py`.

## 2 — Length discipline · Block

Total words vs `words_total`, and each chapter vs its own target.

| | Floor | Target |
|---|---|---|
| Total word count | ±10% | ±5% |
| Shortest chapter | ≥ 75% of target | ≥ 90% |
| Outline budget sum | ±5% | ±5% |

**Also flag directional drift:** if *every* chapter deviates in the same direction,
warn even when the total is in band. The test book's −8.5% across all three chapters
is systematic writer under-delivery, not noise, and at twelve chapters it compounds
into a book visibly thinner than promised. The 60% chapter floor from the old list
was too loose — a chapter at 60% of target is a chapter that didn't get written.

## 3 — Promise coverage · Block + Warn

Does the book deliver what the sales page claims? The architect writes the mapping
from `promise` parts to chapters; validators check it.

- **Floor:** every promise part served by ≥ 1 chapter; every chapter serves ≥ 1 part. Zero unserved.
- **Target:** ≥ 65% of each promise part's key terms actually appear in the chapters serving it.

This is the metric that catches the book that passes every technical check and still
doesn't do what the cover says.

## 4 — Redundancy index · Block + Warn

Two scales of the same failure: the book repeating itself.

| | Floor | Target |
|---|---|---|
| Max chapter-pair 5-gram Jaccard | < 0.18 | < 0.10 |
| Paragraphs repeating an earlier point | ≤ 5% | ≤ 2% |

Length-sensitive by nature — a 3-chapter fixture has 3 pairs, a 12-chapter book has
66. Don't tune the 0.18 until a real book either fails it or passes while visibly
repeating itself.

## 5 — Prose texture score · Warn

Four sub-checks, scored out of 4. **Floor 3/4, target 4/4.**

| Sub-check | Pass condition | Good |
|---|---|---|
| Sentence-length SD | ≥ 6 words | ≥ 8 |
| Flesch reading ease | 50–70 | 55–65 |
| Lexical diversity (MATTR) | ≥ 0.70 | ≥ 0.75 |
| Top sentence opener share | ≤ 20% | ≤ 15% |

Grouped deliberately: these four measure one thing — uniform, flat, short-sentence
prose, the default LLM register. The test book's Flesch 77–81 and SD 5.8 are not two
findings, they are the same finding twice, since Flesch is computed from sentence
length and syllable count.

**Do not optimize Flesch directly** — it moves if you pad syllables, which improves
nothing. Treat SD and MATTR as the real signals and Flesch as corroboration. Fix
this upstream in `style.md` (instruct deliberate length variation, don't simplify
vocabulary below the audience's level), not with a post-hoc rewrite pass.

## 6 — AI-tell density · Warn

Hits per 1,000 words against `style.md` banned patterns.

**Floor ≤ 2.0 / 1k · Target ≤ 0.5 / 1k**, plus per-pattern caps so one tell can't
dominate the budget.

Add **repeated two-word openers** and **paragraph-length variance** to the pattern
set — they catch tells you didn't think to ban, which a fixed phrase list can't.

## 7 — Hallucination rate · Warn + Block

Measured before patching, per 1,000 words.

| | Floor | Target |
|---|---|---|
| Broad (unverified + false + unverifiable-remove) | ≤ 2.0 / 1k | ≤ 1.0 / 1k |
| Strict (false + unverifiable-remove) surviving patch | 0 | 0 |
| Claim extraction density | ≥ 3 claims / 1k words | — |

That last row is the important addition: it measures the **extractor**, not the
auditor. A clean verdict sheet means nothing if claims aren't being found. The test
book's 8 claims in 1,922 words (4.2/1k) clears it, but verify by seeding an
obviously false claim and confirming it is both extracted and rejected.

**Split the verdict vocabulary.** Verifying a claim against the user's own
`00_input/` documents is a *faithfulness* check; verifying it against the world is a
*truth* check. If the auditor validates claims against the same sources that
generated them, that is circular. Record `source-faithful` and `externally-verified`
separately — only the second protects you from a wrong source.

## 8 — Source overlap · Warn

How much of the book is lifted verbatim from your own input documents.

| | Floor | Target |
|---|---|---|
| Longest verbatim run | < 25 words | < 15 words |
| Chapter copied from sources | < 10% | < 5% |

Covers the realistic risk. External plagiarism checking against published works
needs a paid service and stays out of the pipeline; revisit only if you start
publishing on topics with dense existing literature.

## 9 — Cost per book · Report + Block

| | Floor | Target |
|---|---|---|
| Total tokens | ≤ 700k | ≤ 450k |
| Cost at current prices | ≤ $10 | < $5 |
| Digest bundle | ≤ 6,000 tokens | ~4,000 |
| Repair attempts | ≤ 2 per stage | 0 |

**Make per-stage token recording mandatory** — a stage cannot close without it.
Currently it's logged "when the orchestrator reports one," which means the number
you most need for tuning is the one most likely to be missing. Track the per-stage
breakdown, not just the total; drafting and line editing should be ~70% of spend,
and if structural editing is climbing, the digest architecture is leaking.

## 10 — Human edit rate · Report

Share of words you change while a gate is open — snapshot at gate vs. at approval,
measured separately for outline/briefs and for chapter prose.

**No floor.** This one is a trend, and it is the single best proxy you have for
whether the pipeline is actually improving. Book 1 will be high; that's correct and
expected.

**Target by book 5:** < 10% at the outline gate, < 3% on prose. If prose edit rate
isn't falling across books, your `style.md` and briefs aren't absorbing what you
learn — you're hand-fixing the same things repeatedly instead of fixing them
upstream.

---

## Tracked separately (post-launch, by hand)

Not part of the ten — they arrive months later and you can't act on them during a
build. One CSV row per book version: **refund rate** (the truest quality signal you
will ever get), sample-to-purchase conversion, rating and review sentiment.

When refund rate and KPI 10 disagree, believe the refund rate.

---

## What was dropped, and why

- **All of §1 except as rollups** — binary preconditions, not metrics. Zero variance means zero information.
- **Reading grade (4.2)** — redundant with Flesch; same two inputs.
- **Brief fidelity (2.6)** — real signal, but TF-IDF ranking is noisy at chapter length and it overlaps promise coverage. Revisit when you can afford embeddings.
- **Continuity errors (2.8)** — good idea, no cheap reliable measure. The glossary-variant check alone is worth keeping as part of KPI 4.
- **Citation validity (3.4)** — URL liveness folded into build integrity; verified-share folded into KPI 7.
- **Visual defect rate and figure style consistency (5.3, 5.4)** — lint rules, not KPIs. Enforce in the asset-builder prompt and fail the build on hard defects.
- **Structural-editor directive count (2.7)** — keep as a log line, not a KPI. Zero directives on a real book means the stage silently failed, so it's worth watching, but it isn't a quality measure of the book.

---

## Implementation notes

How each KPI is wired, and the decisions the spec above left open.

| KPI | Where | Notes |
|---|---|---|
| 1 | `validate.py` KPI 1 | 12 sub-checks: epubcheck, PDF geometry, fonts, empty pages, links (TOC, internal links, PDF destinations, cited `00_input/` files, dead footnote URLs), footnotes, figures (exist, parse, referenced, hard SVG defects), hard formatting, placeholders, leakage, cover renders, cover legibility. At stage 12 the two cover checks are "n/a (stage 13)"; `package.py` re-validates with them required. Legibility comes from `cover_source/thumb_check.json`, written by cover-sales after reading the 150px render. The four seeded-defect tests (duplicate chapter, dangling figure, TODO, orphan footnote) are permanent in `tests/test_scripts.py`. |
| 2 | KPI 2 | Drift warns when every chapter is more than 3% off target in the same direction. On the test book it does **not** fire: chapter 1 is at 102%, chapters 2 and 3 at 88% and 85%. The −8.5% is the total, not every chapter. |
| 3 | `check.py outline` + KPI 3 | The architect writes `promise_parts` and per-chapter `serves`; the mapping is checked at gate 2 and again at validation. |
| 4 | KPI 4 | Paragraph repeats above 5% block (a floor). Glossary-term spelling variants (e.g. "bed name" vs "bed-name") are reported here as a target miss. |
| 5 | KPI 5 | Scored per chapter; the book score is the weakest chapter. **MATTR uses a 100-word window**: the value depends on window size (the test book scores 0.83 at 50, 0.76 at 100, 0.64 at 250, 0.54 at 500), and 0.70/0.75 fit a 100-word window. |
| 6 | KPI 6 | Density counts every banned-pattern hit, plus repeated two-word openers (each use beyond the 2nd) and 1 hit per chapter with flat paragraph lengths (coefficient of variation < 0.30). Per-pattern caps are the `(max N per 1000 words)` values in `style.md`. |
| 7 | KPI 7 + fact-auditor | Verdicts are now `externally-verified`, `source-faithful`, `unverified`, `needs-hedge`, `false`, `unverifiable-remove` and `not-a-claim`; `check.py audit` rejects the old `verified`. Strict claims surviving patch block; broad rate and extraction density warn. |
| 8 | KPI 8 | 8-word shingles against every readable file in `00_input/` (md, txt, pdf, docx). |
| 9 | KPI 9 + `package.py` | Token counts are mandatory per agent stage (`state.py` refuses to close one without them). Cost uses blended list prices (Sonnet 5.5 ~$3.2/M, Opus 5.5 ~$6.4/M) with no cache discount. The floor is enforced at packaging: `package.py` refuses unless **you** pass `--accept-over-budget`. **Open question:** the README estimates ~950k tokens for a 12-chapter, 40k-word book, so the 700k floor would block a typical book. Calibrate it on the first real run, or scale it with `words_total`. |
| 10 | `human_edits.py` | Snapshot when a gate opens; diff when it's approved or reset. Split into outline (book.yaml, outline, briefs, style, glossary) and prose (`04_edited/`, sales copy). `python scripts/scorecard.py --all` prints the cross-book trend. |

Dropped KPIs from the earlier list (reading grade, brief fidelity, continuity apart from
glossary variants, standalone citation validity, visual lint as a KPI, directive count)
were removed from the validator. The directive count remains a log line,
`logs/04_structural.counts.log`, with a stderr warning at zero.
