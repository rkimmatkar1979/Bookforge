---
description: Show BookForge pipeline state for a book (or list all books).
argument-hint: [slug]
allowed-tools: Bash(python scripts/*), Bash(ls books*), Read
---

If `$ARGUMENTS` is empty: list the folders in `books/` (ignore `.gitkeep`) and, for each,
print the one-line `next:` value from `python scripts/state.py --slug <slug> status`.

Otherwise run `python scripts/state.py --slug $ARGUMENTS status` and print its output
verbatim in a code block. If `books/$ARGUMENTS/07_qa/GATE.md` exists, print it after the
table. Then print one line naming the command that continues the pipeline:
`/make-book $ARGUMENTS` or `/make-book $ARGUMENTS approve` if a gate is waiting.

Read nothing else and change nothing.
