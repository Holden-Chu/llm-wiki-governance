# writings/ — Your Own Authored Content

Your authored output: flash thoughts, spec drafts, article drafts. Distinct from `raw/` (external
captures) and `dialogs/` (AI conversations) by **authorship**.

## Sub-folders by purpose

| Sub-folder | What | Lifespan |
|---|---|---|
| `fleeting/` | Flash thoughts, quick captures | Short — promoted to `wiki/` or discarded |
| `specs/` | Spec drafts (early brainstorm before a formal spec) | Medium — feeds a spec workflow |
| `articles/` | Blog / publication drafts | Variable — exits to publication |

## File naming

`<slug>.md`, kebab-case (dateless; `created` in frontmatter). `fleeting/` may be freeform.

## Frontmatter

```yaml
---
title: ...
type: fleeting | spec | article
topic: <your-topic>
tags: [from wiki/tags.md taxonomy]
created: YYYY-MM-DD
updated: YYYY-MM-DD
status: draft | in-review | shipped | archived   # optional, mostly for specs / articles
ingested: false                                   # default; /ingest may consume it
---
```

## fleeting/ — flash thoughts

Capture without worrying about polish; tags optional at first. Weekly `lint` asks "any fleeting
notes ready to promote?" — a recurring idea → `wiki/concepts/`, a finished argument →
`wiki/syntheses/`, already-covered → archive. After promotion the fleeting page can be deleted (the
wiki page is now canonical).

## specs/ — draft specs

Pre-formal brainstorming. Once mature it can feed `wiki/concepts/` (if it surfaces a reusable
framework), stay as a working artifact, or be archived once the spec ships. `status` tracks the
lifecycle.

## articles/ — publication drafts

Where you draft posts — often built FROM `wiki/syntheses/` + `wiki/concepts/` content. A typical
flow: ask the AI what the wiki has on a topic → it gathers and drafts an outline to
`writings/articles/<slug>.md` → you revise → publish → mark `status: shipped`. Articles do **not** go
back into `wiki/` (they are outputs, not inputs).

## What does NOT belong here

- AI-curated knowledge → `wiki/syntheses/`.
- External captures → `raw/`.
- Pure conversations → `dialogs/`.
- Identity → `context/`.
