# Support scripts

Scripts used by every stage rather than being a stage themselves. All take `--slug`,
write only under `books/<slug>/`, and exit non-zero with one stderr line on failure.

## init_book.py

Scaffolds `books/<slug>/`, copies `templates/book.yaml.example` to `01_spec/book.yaml`
and creates `state.json`. Safe to re-run: never overwrites. `--fixture tiny-book` seeds
the 3-chapter test book's inputs.

## state.py

The pipeline's memory. See [state and recovery](../pipeline/03-state-and-recovery.md).
Subcommands: `next`, `mark`, `pending`, `approve`, `reset`, `repair`, `check`, `status`.
Agent stages can't close without `--tokens`.

## prompt.py

Builds each agent's exact prompt: stable prefix, then scoped tail. See
[prompts and caching](../pipeline/04-prompts-and-caching.md).

## check.py

Contract checks run right after each agent stage:

| Subcommand | After | Checks |
|---|---|---|
| `book` | preflight | book.yaml schema, names every missing field |
| `intake` | 00 | three reports exist and aren't empty |
| `outline` | 01 | schema, chapter count, word sum ±5%, briefs, promise mapping, banned patterns, glossary |
| `directives` | 04 | schema, chapter numbers; logs counts, warns on zero |
| `audit` | 07 | every claim has a legal verdict, patch schema, patches present when needed |
| `cover` | 13 | cover SVG, sales sections, pricing, thumbnail legible, premium bonuses |

## gate.py

Writes `07_qa/GATE.md` (under 30 lines), marks the next stage blocked, and snapshots the
files you may edit. `--repair` writes the repair-cap gate. See [gates](../pipeline/02-gates.md).

## scorecard.py

`07_qa/metrics.json`, the 10-KPI scorecard for one build. `--all` prints one line per
book: version, ships, floors and targets met, tokens, cost, edit rates, for watching the
trend across books.

## human_edits.py

KPI 10. Snapshots files when a gate opens, diffs them word by word when it's approved or
reset, and appends to `07_qa/human_edits.json`. Split into outline (book.yaml, outline,
briefs, style, glossary) and prose (`04_edited/`, sales copy).

## lib/

| Module | Holds |
|---|---|
| `common.py` | paths, schema validation, word counts, tool finder (`BOOKFORGE_TYPST`/`PANDOC`/`JAVA` overrides) |
| `metrics.py` | every KPI threshold and measurement |
| `shingle.py` | 5-gram shingles and Jaccard for duplicate chapters |
| `readability.py` | Flesch and sentence-length statistics |
