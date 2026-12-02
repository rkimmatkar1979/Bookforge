# apply_patches.py (stage 08_patch)

**Does.** Applies the fact auditor's `07_qa/patches.json` to `04_edited/*.md`.
**All or nothing.**

## Process

1. Validate `patches.json` against `schemas/patches.schema.json`.
2. Resolve each patch's `file` (a chapter number, or a path in `04_edited/`).
3. Match `find` with whitespace, line wraps and blockquote markers treated as flexible.
4. If any `find` is **absent** or matches **more than once**, abort: no file is written.
5. Otherwise apply every patch in memory, write the files, log the count.

```
python scripts/apply_patches.py --slug S            # apply
python scripts/apply_patches.py --slug S --dry-run  # check only
```
