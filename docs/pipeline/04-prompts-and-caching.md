# Prompts and caching

The orchestrator never writes an agent prompt by hand. Every prompt is the exact output
of `scripts/prompt.py`, passed verbatim as the subagent's task:

```
python scripts/prompt.py --slug S --agent chapter-writer --item 3
python scripts/prompt.py --slug S --agent asset-builder --item fig-02
python scripts/prompt.py --slug S --agent cover-sales --item thumb-check
```

## Why a script builds prompts

1. **Stable prefix for prompt caching.** Each prompt starts with a `<bookforge-prefix>`
   block: `book.yaml`, then (from the drafting stages on) `style.md`, `glossary.md` and
   the list of chapter titles. These bytes are identical for every chapter, so parallel
   calls share a cached prefix. They are never templated or reordered per chapter.
2. **Scoped inputs.** The script decides what each agent sees: a chapter writer gets only
   its own brief; a line editor gets only its own chapter's directives; the repair agent
   gets only the failing report and the files it may touch.

## Prompt shape

```
<bookforge-prefix>
## book.yaml
...
## style.md
...
## glossary.md
...
## chapter titles (cross-reference only; never write another chapter's content)
1. Why Gardens Forget (#ch-01)
...
</bookforge-prefix>

Job: books/<slug>. Stage 02_draft. Your chapter: 3.
Chapter spec: {...this chapter's outline entry only...}
Your brief: ...
Write: books/<slug>/03_draft/03-<slug>.md and .../digests/03.json
```

Everything after the prefix is the per-call tail. Agents before the style guide exists
(intake, architect) get a prefix holding `book.yaml` only.
