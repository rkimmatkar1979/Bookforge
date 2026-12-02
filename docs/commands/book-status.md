# /book-status [slug]

Read-only. Definition: [`.claude/commands/book-status.md`](../../.claude/commands/book-status.md).

- **No slug:** lists every book in `books/` with its next step.
- **With a slug:** prints `python scripts/state.py --slug <slug> status` (each stage,
  gate, tokens, repair attempts, next step), then `GATE.md` if a gate is open, then the
  command that continues: `/make-book <slug>` or `/make-book <slug> approve`.

For the cross-book KPI trend, run `python scripts/scorecard.py --all`.
