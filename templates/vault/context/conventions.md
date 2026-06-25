---
type: conventions
---

# Writing & Structure Conventions

The cross-vault convention summary: language, file naming, frontmatter, wikilinks, and the per-type
page checklists. `/tidy` reads this file as the authority on per-type frontmatter. The full wiki
page-type standards — each type's completion **hard gate** + the Governance-fields policy — live in
`wiki/instructions.md` (canonical). **When the two disagree, `wiki/instructions.md` wins.**

## Language

The conversation + write-back language is configured in `.vault-meta.toml`
(`language.writeback_label`); the loader resolves it at preflight. Language-neutral rules that always
hold:

- **Quoted source material** keeps its original language, verbatim — never translate a quote, an
  article, a transcript, or a paper you file. The point of `raw/` is to preserve the original.
- **Code, identifiers, technical terms, proper nouns** stay in their canonical form (usually
  English, e.g. `progressive disclosure`, `OKR`) — do not force-translate them.

## Punctuation

Punctuation conventions depend on your write-back language. If your language has a style worth
standardizing, document it here so the pipeline writes consistently. (For example, CJK vaults
typically use full-width punctuation for prose but half-width ASCII for code, paths, and numbers,
with a half-width space at the CJK–English boundary.) For an English vault, leave this as-is —
standard ASCII punctuation.

## File naming

**All note filenames are dateless `<slug>.md`** — every folder (`wiki/`, `raw/`, `dialogs/`,
`writings/`). Dates live in frontmatter (`created`, `updated`, `published`), never in the filename;
`lint` flags any `^YYYY-MM-DD` filename prefix. (A daily note, if you keep one, is the one exception:
`YYYY-MM-DD.md`.)

Slugs: lowercase, hyphens only — no spaces, no underscores, ASCII-friendly. In `raw/`, `dialogs/`,
and `writings/`, frontmatter `created` / `date` is the chronological key.

## Frontmatter

Every note starts with YAML frontmatter — the `instructions.md` folder maps and the generated nav
files (`wiki/index.md`, `wiki/log.md`, `wiki/tags.md`) are the exceptions and carry none:

```yaml
---
title: <human-readable title>
type: source | concept | entity | synthesis | identity | log | dialog | fleeting | spec | article | project | person | charter
topic: <your-topic>          # one of your active topics (see wiki/instructions.md); omit for context/
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: ["[[wiki/sources/<slug>]]", ...]
tags: [from wiki/tags.md controlled taxonomy]
---
```

Per-type extras:

- **`source` (raw/ file)**: `source` (original URL), `author`, `published` (original publication
  date), `description` (optional capture summary), `ingested`, `ingested_date`.
- **`source` (wiki/sources/ page)**: `raw: ../raw/<filename>` back-pointer; `source:` + `published:`
  for the original URL / date.
- **`entity`**: `category` (person | brand | place | product | event).
- **`concept`**: optional `aliases: [...]` for term variations.
- **`dialog`**: `date`, `last_updated`, `status: ongoing|resolved`, `participants: [...]`, optional
  `dialog_type` (see `dialogs/instructions.md`).
- **`fleeting | spec | article`**: optional `status: draft|in-review|shipped|archived`.
- **wiki types (`source`/`concept`/`entity`/`synthesis`) — governance**: `confidence`, `depth`
  (`shallow|medium|deep`), `last_reviewed`, `evidence_class`, `review_mode`; `status` only for
  `synthesis` (`ongoing|resolved`); track evolution with `superseded_by` / `supersedes` /
  `deprecated`; do **not** use a `contested` field (write disputes into the body). **Authoritative
  definition: `wiki/instructions.md` §Governance fields.** All are known `tidy` fields — never
  flagged as drift or stripped.
- **wiki `source`/`concept` — pipeline & routing**: `pipeline_subject: true` (optional; **set only
  at Stage B after review** — exempts a page whose subject *is* the pipeline from the codename
  detector); `topic_decision:` (optional; for multi-topic source pages). Both are known `tidy` fields.
- **deferred-proposal fields** (`proposed_tags`, `proposed_concepts`, `proposed_entities`): written by
  `/tidy` / `lint` when a new tag / concept / entity is surfaced but deferred for your approval —
  known fields, never flagged as drift or stripped.

**Non-note state files** (`_governance/` candidates, `_proposals/` run artifacts, `_campaigns/`
state, `_lint_runs/` diagnostics) are pipeline working-state, not notes — their schemas live in the
pipeline spec; `/tidy` never scans them.

**Field-naming canon**: the URL field is `source:` (not `source_url:` / `url:`); the original
publication date is `published:`; the topic field is `topic:` (singular, never `topics:`).

## Wikilinks

- **Absolute** (preferred): `[[wiki/concepts/<slug>]]` — never breaks if a file moves.
- **Display text**: `[[wiki/concepts/<slug>|display text]]`.
- **Inside markdown tables**: escape the pipe in a display-alias link — `[[wiki/X\|alias]]` — a bare
  `|` would break the column. The `\|` escape is correct CommonMark; `lint` must not flag it.

## Source page must include

1. TL;DR (3–5 sentences).
2. Key claims, distinguishing direct source claims from curator inference.
3. Concrete examples / cases when the raw source contains them.
4. Verbatim quotes worth preserving (original language, marked with `>`).
5. Relationship to existing wiki: which pages this **strengthens / extends / contradicts / limits**.
6. Limitations / open questions.

## Concept / entity page must include

- One-sentence definition / positioning.
- Why the concept matters; who / when / where it applies.
- How it works: mechanism, workflow, decision rule, or components.
- Examples when anchor sources contain them.
- Applies / does not apply (scope boundary).
- Failure modes / anti-patterns.
- Adjacent concept boundaries.
- 1+ wikilink to a source page (avoid orphan concepts; if none, mark `(folk knowledge)`).

## Synthesis page must include

- The question the synthesis answers.
- Inputs compared (source / concept / dialog / writing pages).
- Current conclusion (mark `(inference)` if LLM-derived, not directly stated by sources).
- Comparison / conflict / hierarchy.
- Transferable framework, decision rule, taxonomy, or tradeoff.
- Evidence list with wikilinks to all source pages.
- Why it matters (the decision / workflow it informs).
- Rewrite triggers / open questions.
