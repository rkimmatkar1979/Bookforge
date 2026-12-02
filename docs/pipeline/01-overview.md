# Pipeline overview

A book moves through 15 stages. Every stage reads files, writes files and exits. Stages
never talk to each other: the files on disk in `books/<slug>/` are the only hand-off.

```
00_intake          agent  intake
   >> GATE 1  sources_approved     you read the gap list
01_architect       agent  architect
   >> GATE 2  outline_approved     you approve outline + style (highest leverage)
02_draft           agent  chapter-writer × N        parallel
03_digest          script digest_bundle.py
04_structural      agent  structural-editor          digests only
05_line_edit       agent  line-editor × N            parallel
06_claims          script extract_claims.py
07_fact_audit      agent  fact-auditor
08_patch           script apply_patches.py
09_figures         agent  asset-builder × N          parallel
10_assemble        script assemble.py
11_build           script build.py
12_validate        script validate.py  → repair agent, max 2 attempts
13_cover_sales     agent  cover-sales  + render_cover.py
   >> GATE 3  final_read           you read the book, cover and sales page
14_package         script package.py
```

## Who does what

- **Agents** (`.claude/agents/`) do work that needs judgment: planning, writing, editing,
  fact-checking, design. Each reads only the files its job needs.
- **Scripts** (`scripts/`) do everything deterministic: assembling, building, extracting
  claims, checking duplicates, counting words, validating.
- **The orchestrator** (`/make-book`) is a dispatcher. It asks `state.py` what to do next,
  runs that stage, checks the result, records it, and stops at gates.

## The job folder

```
books/<slug>/
  00_input/       your sources (PDF, docx, md, links.txt)
  01_spec/        book.yaml (yours), style.md, glossary.md, positioning.md
  02_outline/     outline.json, briefs/NN.md
  03_draft/       NN-slug.md drafts, digests/NN.json, digest_bundle.json
  04_edited/      directives.json, NN-slug.md edited chapters
  05_assets/      fig-NN.svg
  06_build/       manuscript.md, book.pdf, book.epub, bonuses/, <slug>-v1.0.zip
  07_qa/          source_index, gap_list, claims, verdicts, patches, validation.json,
                  metrics.json, GATE.md, human_edits.json
  08_publish/     cover.png (+ @2x, thumbnail), cover_source/, sales_page.md, pricing.md
  logs/           one line per stage or agent instance
  state.json      the pipeline's memory
```

## Related pages

- [Gates](02-gates.md) · [State and recovery](03-state-and-recovery.md) · [Prompts and caching](04-prompts-and-caching.md)
- [`/make-book`](../commands/make-book.md), the orchestrator that runs these stages
