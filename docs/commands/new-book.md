# /new-book &lt;slug&gt; [--fixture tiny-book]

Scaffolds a job folder by running `python scripts/init_book.py --slug <slug>`.
Definition: [`.claude/commands/new-book.md`](../../.claude/commands/new-book.md).

## Then you

1. Put source material in `books/<slug>/00_input/` (PDF, `.docx`, `.md` notes, and a
   `links.txt` with one URL per line).
2. Edit `books/<slug>/01_spec/book.yaml`, about 15 lines and the only file you must write:

```yaml
slug: habit-systems
title: "The Quiet System"
subtitle: "Building habits that survive a bad week"
audience: "Knowledge workers who have tried and abandoned habit apps"
promise: "Reader leaves with one personal system they can run on their worst day"
voice: "Direct, warm, concrete. First person sparingly. No hustle language."
chapters: 12
words_total: 40000
trim: screen            # screen | 6x9 | 7x10
tier: standard          # standard | premium (adds bonuses)
forbidden_claims: [medical outcomes, income guarantees]
citation_policy: inline-footnotes
pen_name: "A. Rao"
```

3. Run [`/make-book <slug>`](make-book.md).

`--fixture tiny-book` seeds the bundled 3-chapter test book instead.
