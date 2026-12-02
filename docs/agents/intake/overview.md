# intake: overview

| Stage | Model | Tools | Runs |
|---|---|---|---|
| `00_intake` | Sonnet | Read, Bash, WebFetch | once, at the start |

**What it does.** Reads everything in `00_input/` and reports what each source is good
for, which parts of the book's promise have no supporting material, and how the book
should be positioned.

**Why it exists.** The gap list is the first reality check. It tells you, before any
writing happens, whether your sources can actually support the promise in `book.yaml`.
It is deliberately blunt: it does not paper over gaps.

**What it never does.** Write book prose, invent a topic, modify `00_input/`, install
anything, or ask you questions. Open issues go into its output files.

**Followed by.** [Gate 1](../../pipeline/02-gates.md): you read the gap list and decide.

**KPIs it influences.** KPI 3 (promise coverage): its promise breakdown feeds the
architect's `promise_parts`. KPI 8 (source overlap): its source index lists what may be
quoted.

**In this folder:** [process](process.md) · [inputs and outputs](inputs-outputs.md) ·
definition: [`.claude/agents/intake.md`](../../../.claude/agents/intake.md)
