# BookForge documentation

BookForge turns your source material into a finished ebook bundle (PDF, EPUB, cover,
Gumroad sales copy) through a 15-stage pipeline with three human gates. These pages
explain each part on its own, so you can read only what you need.

## Start here

1. [Pipeline overview](pipeline/01-overview.md): the 15 stages and who does what
2. [Gates](pipeline/02-gates.md): where the pipeline stops for your decisions
3. [The `/make-book` command](commands/make-book.md): how the orchestrator runs it all

## How this folder is organised

| Folder | What's inside |
|---|---|
| [`pipeline/`](pipeline/) | Processes shared by every stage: overview, gates, state and recovery, prompts and caching |
| [`agents/`](agents/) | One folder per agent, each with `overview.md`, `process.md` and `inputs-outputs.md` |
| [`scripts/`](scripts/) | One page per deterministic stage script, plus the support scripts |
| [`commands/`](commands/) | The three slash commands: `/new-book`, `/make-book`, `/book-status` |

Quality is defined in [`../KPIS.md`](../KPIS.md) (the 10 KPIs). The original requirements
are in [`../BOOKFORGE_BUILD_SPEC.md`](../BOOKFORGE_BUILD_SPEC.md).

## The agents, in pipeline order

| Stage | Agent | Model | One line |
|---|---|---|---|
| 00 | [intake](agents/intake/overview.md) | Sonnet | Indexes your sources and lists the gaps against the book's promise |
| 01 | [architect](agents/architect/overview.md) | Opus | Designs the book: outline, briefs, style guide, glossary |
| 02 | [chapter-writer](agents/chapter-writer/overview.md) | Sonnet ×N | Drafts one chapter from its own brief, plus a digest |
| 04 | [structural-editor](agents/structural-editor/overview.md) | Opus | Judges the whole book from digests and writes directives |
| 05 | [line-editor](agents/line-editor/overview.md) | Sonnet ×N | Rewrites one chapter: directives, line edit and voice in one pass |
| 07 | [fact-auditor](agents/fact-auditor/overview.md) | Sonnet | Checks extracted claims and writes exact patches |
| 09 | [asset-builder](agents/asset-builder/overview.md) | Sonnet ×N | Draws one figure as SVG |
| 13 | [cover-sales](agents/cover-sales/overview.md) | Opus | Designs the cover, writes the sales page and pricing |
| — | [repair](agents/repair/overview.md) | Sonnet | Fixes the files a failed validation names (max 2 tries) |

## The scripts, in pipeline order

| Stage | Script | Page |
|---|---|---|
| 03 | `digest_bundle.py` | [digest-bundle](scripts/digest-bundle.md) |
| 06 | `extract_claims.py` | [extract-claims](scripts/extract-claims.md) |
| 08 | `apply_patches.py` | [apply-patches](scripts/apply-patches.md) |
| 10 | `assemble.py` | [assemble](scripts/assemble.md) |
| 11 | `build.py` | [build](scripts/build.md) |
| 12 | `validate.py` | [validate](scripts/validate.md) |
| 13 | `render_cover.py` | [render-cover](scripts/render-cover.md) |
| 14 | `package.py` | [package](scripts/package.md) |
| all | `state.py`, `prompt.py`, `check.py`, `gate.py`, `scorecard.py`, `human_edits.py`, `init_book.py` | [support-scripts](scripts/support-scripts.md) |
