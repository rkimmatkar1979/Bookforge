# package.py (stage 14_package)

**Does.** Makes the sellable zip `06_build/<slug>-v<version>.zip` after gate 3.

## Process

1. Require `book.pdf` and `book.epub`.
2. If `cover.png` is newer than the EPUB, rebuild the EPUB with the cover embedded.
3. Re-run the full 10-KPI validation **with the cover checks required** (KPI 1 must be 12/12).
   Any blocking floor failure stops packaging.
4. **Cost floor (KPI 9):** if the book used more than 700k tokens or $10, refuse unless
   *you* pass `--accept-over-budget`. The orchestrator never passes it.
5. Zip `<slug>.pdf`, `<slug>.epub`, `cover.png` and any `bonuses/`.

```
python scripts/package.py --slug S
python scripts/package.py --slug S --accept-over-budget
```

Uploading to Gumroad stays manual.
