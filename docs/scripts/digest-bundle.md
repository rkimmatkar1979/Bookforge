# digest_bundle.py (stage 03_digest)

**Does.** Concatenates `03_draft/digests/*.json` into `03_draft/digest_bundle.json`,
the only whole-book view the structural editor and cover-sales agent ever get.

## Process

1. Load the outline; for each chapter, load `digests/NN.json`.
2. Validate each against `schemas/digest.schema.json`; check `n` matches the file.
3. Count words across the digest's text fields: **fail if any digest is over 300**.
4. Write the bundle and estimate its tokens (~4 characters per token).
5. **Fail if over 6,000 tokens**; warn if over 4,000.

## Run

```
python scripts/digest_bundle.py --slug S
```

Fails with one stderr line naming each missing, invalid or over-long digest.
Related: [chapter-writer](../agents/chapter-writer/overview.md) writes the digests.
