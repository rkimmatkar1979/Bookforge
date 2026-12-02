# build.py (stage 11_build)

**Does.** Turns `06_build/manuscript.md` into `book.pdf` (Pandoc → Typst) and
`book.epub` (Pandoc).

## Process

1. Write `06_build/build_config.json`: title, author, language, `trim`, page size.
2. Pandoc converts the manuscript to Typst (`body.typ`), which is inlined into
   `templates/book.typ` to make `06_build/book.typ`.
3. `typst compile --root books/<slug>` makes `book.pdf`: embedded fonts, a clickable
   contents page, PDF bookmarks.
4. Pandoc makes `book.epub` with `templates/epub.css`, a contents page split per
   chapter, and the cover if `08_publish/cover.png` exists.

| `trim` | Page | Margins |
|---|---|---|
| `screen` | A5 (5.83 × 8.27 in) | symmetric, coloured clickable links |
| `6x9`, `7x10` | as named | mirrored inside/outside gutters for print-on-demand |

```
python scripts/build.py --slug S              # both
python scripts/build.py --slug S --pdf-only
python scripts/build.py --slug S --epub-only
```

Needs Typst and Pandoc (found on PATH or in their default Windows install folders).
