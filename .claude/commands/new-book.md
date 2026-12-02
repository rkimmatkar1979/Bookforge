---
description: Scaffold a new BookForge job folder.
argument-hint: <slug> [--fixture tiny-book]
allowed-tools: Bash(python scripts/init_book.py*)
---

Run `python scripts/init_book.py --slug $ARGUMENTS` and print its output.

Then print these next steps, with the slug filled in, and stop:

1. Put source material in `books/<slug>/00_input/` (PDFs, .docx, .md notes, and a
   `links.txt` with one URL per line).
2. Edit `books/<slug>/01_spec/book.yaml` (about 15 lines; it is the only file you must write).
3. Run `/make-book <slug>`.

Do not edit book.yaml yourself and do not start the pipeline.
