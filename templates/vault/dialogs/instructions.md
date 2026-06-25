# dialogs/ — AI Conversation Archive

Manually saved, **curated** discussions with the AI — summary AND content. Not every chat: a
separate verbatim transcript log, if you keep one, handles that. Dialogs are the curated subset worth
re-reading.

## When to save a dialog

- You say "save this discussion" / "log this".
- You say "I'll come back later" — save with `status: ongoing`.
- The AI judges the discussion has lasting value (design decisions, multi-step reasoning).
- A discussion crosses session boundaries — save before ending so the next session can continue.

## File pattern

`dialogs/<kebab-slug>.md` (dateless; `date` in frontmatter). Slug: 3–5 words capturing the topic.

## Frontmatter

```yaml
---
title: <human-readable title>
type: dialog
topic: <your-topic>
tags: [from wiki/tags.md taxonomy]
date: YYYY-MM-DD                  # discussion start
last_updated: YYYY-MM-DD
status: ongoing | resolved
participants: [you, ai]
dialog_type: decision-rca | exploration   # optional; see "Typed dialogs" below
---
```

## Page structure

```markdown
# <Title>

## Summary
2–3 sentence high-level summary (the AI writes this on save).

## Key Decisions / Conclusions
- ...

## Unresolved
- (carry to next session)

## Full Content
Either a verbatim transcript, a curated turn-by-turn digest, or a pointer to an external transcript
store. Pick by value: high-value architectural debates → verbatim; routine Q&A → digest.
```

## Typed dialogs (`dialog_type`)

A dialog may declare `dialog_type`. Two values are known — **`decision-rca`** (below) and
**`exploration`** (an open-ended discussion with no single decision); add more as you encounter them.
`/tidy` may add the field if absent but never overwrites or strips it.

### `decision-rca` — diagnosed a problem and decided a fix

Use when the conversation reached a real conclusion (root cause found, solution decided). It carries
a structured preamble — that preamble, not a transcript, is the reusable value a future `/ingest`
reads:

```markdown
## Background    — what prompted this; the symptom as first seen
## Purpose       — what had to be decided
## Root causes   — the actual diagnosis
## Decisions     — what was decided, with the why
## Open items    — carried forward / pending verification
## Full Content  — verbatim load-bearing fragments, extracted by theme, each labelled with its
                   provenance (which session / who said it)
```

**Provenance rule (for `/ingest` later).** A decision-rca body legitimately contains pipeline /
governance process language (round numbers, candidate IDs) — fine *here*, since a dialog is a source,
not a wiki page. When this dialog is distilled, those sections are operational provenance: cite them
in `log.md` / the proposal, and abstract only the transferable concept into the wiki body. The
canonical wiki page must still satisfy the no-process-language rule; it does not inherit the dialog's
process detail.

## Promoting a dialog to wiki/syntheses/

When a dialog reaches a stable conclusion AND has reusable insight, the AI asks "Promote this to
`wiki/syntheses/`?"; on your confirm it creates the synthesis page. The dialog stays — it is the
source; the synthesis is the distilled output. `status: resolved` marks a dialog eligible for
promotion.

## What does NOT belong here

- Routine "thanks / got it" exchanges.
- Curated knowledge → `wiki/`.
- Articles you've read → `raw/`.
- Your own writing → `writings/`.
