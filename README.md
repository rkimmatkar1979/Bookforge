# BookForge

A Claude Code project that turns your source material into a finished ebook bundle
(PDF + EPUB + cover + Gumroad sales copy). It is a pipeline with three human gates; it
does not write anything until you approve the plan.

Full documentation, one folder per agent: [docs/README.md](docs/README.md).

## Usage: three commands

```
/new-book habit-systems          # 1. scaffold books/habit-systems/
                                 #    then: add sources to 00_input/, edit 01_spec/book.yaml
/make-book habit-systems         # 2. run; stops at each gate with books/<slug>/07_qa/GATE.md
/make-book habit-systems approve # 3. approve the waiting gate and continue (repeat per gate)
```

`/book-status habit-systems` shows where a book is. Re-running `/make-book` always resumes;
to redo a stage: `python scripts/state.py --slug habit-systems reset --from 05_line_edit`.

The gates:

1. **Sources**: read `07_qa/gap_list.md`. Proceed, add sources, or narrow the promise.
2. **Outline and style**: approve `02_outline/outline.json`, the briefs and `01_spec/style.md`.
   This is the decision that matters most; edit those files freely before approving.
3. **Final read**: read `06_build/book.pdf` end to end, check the cover and sales page.
   Approving packages `06_build/<slug>-v<version>.zip`. Upload to Gumroad by hand.

## Pipeline

```
00_intake        intake agent              >> gate 1
01_architect     architect agent (opus)    >> gate 2
02_draft         chapter-writer × N        parallel, own brief only
03_digest        digest_bundle.py          ≤300 words/chapter, bundle ≤6000 tokens
04_structural    structural-editor (opus)  digests only, never prose
05_line_edit     line-editor × N           parallel, one chapter each
06_claims        extract_claims.py
07_fact_audit    fact-auditor              claims table only
08_patch         apply_patches.py          all-or-nothing
09_figures       asset-builder × figures   parallel
10_assemble      assemble.py
11_build         build.py                  Typst PDF + Pandoc EPUB
12_validate      validate.py               10 KPIs; → repair agent, max 2 attempts
13_cover_sales   cover-sales (opus) + render_cover.py   >> gate 3
14_package       package.py                re-validates with cover; cost floor
```

## Quality: 10 KPIs

Every build is scored on ten KPIs ([KPIS.md](KPIS.md)), each with a floor (the book does not
ship below it) and a target. `validate.py` writes `07_qa/validation.json` and the scorecard
`07_qa/metrics.json`; the final gate shows the summary.

| # | KPI | Floor |
|---|---|---|
| 1 | Build integrity | 12/12 sub-checks |
| 2 | Length discipline | total ±10%, chapter ≥ 75% |
| 3 | Promise coverage | every promise part served |
| 4 | Redundancy index | chapter pair < 0.18, paragraph repeats ≤ 5% |
| 5 | Prose texture | ≥ 3/4 (sentence SD, Flesch, MATTR, openers), warn |
| 6 | AI-tell density | ≤ 2.0 / 1k words, warn |
| 7 | Hallucination rate | strict 0 (blocks); broad ≤ 2.0 / 1k |
| 8 | Source overlap | run < 25 words, share < 10%, warn |
| 9 | Cost per book | ≤ 700k tokens / $10 (enforced at packaging) |
| 10 | Human edit rate | report; the trend across books matters |

`python scripts/scorecard.py --all` prints one line per book, so you can watch the trend.

## Setup

- Python 3.11+ with `pip install pyyaml jsonschema pypdf textstat jinja2 pytest`
- [Typst](https://typst.app) (PDF and cover rendering), [Pandoc](https://pandoc.org) 3.x
  (EPUB, Markdown→Typst), Java 11+ (epubcheck, fetched automatically on first validate).
  On Windows: `winget install Typst.Typst JohnMacFarlane.Pandoc EclipseAdoptium.Temurin.21.JRE`.
- Run `python -m pytest tests/` to check the install.

Without spending tokens, `python tests/smoke_run.py --slug demo` runs the whole pipeline
on the bundled 3-chapter fixture, with pre-made files standing in for the agents. Add
`--approve` at each gate.

## Token and cost estimate per book

Estimate for the reference book (12 chapters, 40,000 words, ~8 figures, standard tier),
at API list prices for Sonnet 5.5 ($2 in / $10 out per million tokens, $0.10 cached
input) and Opus 5.5 ($4 / $20, $0.20 cached). The `model: sonnet|opus` aliases in the
agent files resolve to the current models.

| Stage | Model | Input tokens | Output tokens |
|---|---|---|---|
| intake (sources ~60k) | Sonnet | ~70k | ~4k |
| architect | Opus | ~25k | ~18k |
| chapter-writer × 12 | Sonnet | ~180k | ~60k |
| structural-editor | Opus | ~12k | ~3k |
| line-editor × 12 | Sonnet | ~240k | ~60k |
| fact-auditor (with web search) | Sonnet | ~120k | ~15k |
| asset-builder × 8 | Sonnet | ~100k | ~25k |
| cover-sales (2 passes) | Opus | ~35k | ~10k |
| repair (if needed) | Sonnet | ~20k | ~5k |
| orchestrator (/make-book session) | session model | ~150k | ~10k |
| **Total** | | **~950k** | **~210k** |

That is roughly **$5-8 per book** at list prices with the orchestrator on Sonnet, about
$1 more with it on Opus, and up to ~$12 when the fact audit needs many web searches or
repairs run. Subagent system prompts and the shared `<bookforge-prefix>` block are
cached across the parallel calls, which is where most of the input volume sits. On a
Claude subscription these runs count against plan usage instead of per-token billing.
Cost scales close to linearly with `words_total`. Numbers are planning estimates, not
measurements: the per-stage `tokens` field in `state.json` records actuals when the
orchestrator reports them.

## Layout

```
.claude/agents/      nine agent definitions (inputs/outputs declared in each)
.claude/commands/    make-book, book-status, new-book
scripts/             all deterministic work (state, prompts, checks, build, validate)
templates/           book.yaml / style.md examples, Jinja front/back matter, Typst, EPUB CSS
schemas/             book, outline, digest, state, directives, patches
tests/               fixture book, pytest suite, smoke_run.py pipeline driver
books/<slug>/        one job folder per book (see BOOKFORGE_BUILD_SPEC.md §3)
```
