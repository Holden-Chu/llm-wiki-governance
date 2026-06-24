---
name: query
description: "The read side of the user's knowledge wiki (in-vault). Use when answering a knowledge question from the wiki, comparing concepts, explaining prior curated notes, or assessing whether a new conclusion is worth saving. Triggered by /query plus a question, or natural-language asks like 'what is X', 'explain Y', 'compare A and B'. This skill is read-only: crystallization produces a triage recommendation + draft only — approved writes execute under the ingest spec's Crystallize write path, never under this skill's own rules."
---

# Query — the read side of the knowledge wiki

## Preflight — vault-root gate (every run, before anything else)

This skill is **global** but operates on knowledge-vault-relative paths (`wiki/`, `raw/`, `dialogs/`, `writings/`), so it is only correct when `cwd` is the knowledge vault root. Verify first; abort loud if not (same gate as `/ingest`):

1. **Resolve config.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/lib/vault_meta.py --vault .` and read its resolved summary into context (`config source`/`mode`/`language_label`/`marker`/`folders`/critic policy). If it errors — canonical mode with a missing/invalid `.vault-meta.toml` — **abort loud** (never guess). These resolved values drive the rest of this run (the marker below; the write-back language in Step 4).
2. cwd must contain **both** `wiki/instructions.md` and a root instructions file (`CLAUDE.md` **or** `AGENTS.md`) carrying the resolved **vault marker** (`vault.marker`). Missing either, abort and do not proceed, with:
   > ABORT: query must run from the knowledge vault root (cwd is missing `wiki/instructions.md` + the vault marker). `cd` to the vault root and retry.
3. Never substitute a guessed path or operate outside the verified vault.


## Trigger

- User types `/query <question>`
- User asks a natural-language question whose shape is "what is X / explain Y / compare A and B / teach me ..."

## Pipeline

### Step 1: Routing

Route by question shape:

| Question shape | Primary route |
|---|---|
| "What is X" / "explain Y" / "teach me ..." | wiki |
| "We discussed X recently" / "I said ..." | dialogs |
| "Compare A and B" | wiki (may span multiple topics) |

All questions route to the wiki.

**Fallback rule:** If `wiki/index.md` returns no relevant candidates (Step 2) **or** the drill in Step 3 yields no usable content, report "not found" to the user.

### Step 2: Read wiki/index.md

**Always read `index.md` first.** From the index, identify candidate sources / concepts / entities / syntheses.
Do not scan folders directly. `index.md` is the token-efficient entry point.
Also read `context/wiki-purpose.md` for the topic's **Goal / Thesis** (R20) — frame the answer within that intent; if the question falls outside the topic's declared scope, say so rather than over-reaching. (Read-only; query never edits the charter.)

**If `index.md` yields zero relevant candidates → report "not found" per the fallback rule in Step 1.**

### Step 3: Drill into relevant pages

- Select 2–8 most relevant pages from the index
- Read each one in full (not just titles)
- Follow wikilinks to complete context (at most 1 hop, to avoid runaway expansion)
- If the user asks for deeper examples, article-prep synthesis, source/concept boundary review, or a claim seems under-evidenced, follow the `raw:` back-pointer from the relevant source page and inspect the original note. Do this especially when existing source pages lack concrete examples.

**If drilling yields no usable content → report "not found" per the fallback rule in Step 1.**

### Step 4: Synthesize answer

- Respond in the vault's **write-back language** (`language.writeback_label`, resolved at preflight)
- Cite every claim with a wikilink: "Per [[wiki/sources/...]], the conclusion of X is Y"
- Distinguish:
  - **Direct statement** (the source said it explicitly)
  - **(inference)** — an AI synthesis the source did not state directly
- Mark confidence: "high confidence / medium confidence / unverified"
- When sources conflict, **present all sides** and let the user decide


### Step 6: Crystallization triage (**most important step — triage only, this skill never writes under its own rules**)

After answering, **always** assess whether this answer:
- Produced a new synthesis (multi-source comparison / evolving argument / staged conclusion)
- Touched a concept or entity page that does not yet exist
- Has repeat-reference value for future decisions

Use this triage router to recommend a target:

| Query result | Recommended target |
|---|---|
| A source page is missing examples, metrics, limitations, or source/curator distinction | Update the existing `wiki/sources/<slug>.md` |
| A single abstract term became clearer: definition, mechanism, scope, failure mode, examples | Update or create `wiki/concepts/<slug>.md` |
| Multiple sources reinforce one existing concept but do not produce a new argument | Update the existing concept, not synthesis |
| Multiple sources conflict, form layers, produce a tradeoff, decision, taxonomy, or transferable framework | Create or update `wiki/syntheses/<slug>.md` |
| The conclusion implies a **structural problem between existing pages** (duplicate, drift, merge) | File a `_governance/` candidate (spec §11.2) — do NOT write the pages |
| The answer is useful only once and has no repeat-reference value | Do not save |

Present the triage as a draft + write plan and ask for confirmation:
- target file(s) and section(s) to add or update
- source pages / wiki pages / discussion points used
- what is direct source claim vs `(inference)` / curator interpretation

For synthesis, ask:
> "This analysis looks worth keeping. I suggest saving it to [[wiki/syntheses/<suggested-slug>]]. I will write the following section: ... Shall I proceed?"

For concept/source updates, ask the equivalent target-specific question rather than defaulting to synthesis.

On user confirmation, **execute the write under the ingest spec's Crystallize write path** (`distillation-pipeline.md`, the "Crystallize write path (query-initiated)" section under §9) — preflight, template + frontmatter ops, `index.md` refresh, `log.md` event `query-crystallize`, never touching any `ingested:` flag. During a campaign, the §11.3 binding verdicts apply. This skill carries no write rules of its own — the spec section is the contract.

On decline or hesitation:
- Do not save
- Mention in the current dialog: "if you want to keep it later, tell me"

### Step 7: Log

```
## [YYYY-MM-DD HH:MM] query | <topic or question> | answered with N sources
## [YYYY-MM-DD HH:MM] query-crystallize | <target slug> | Curator-approved; written per the Crystallize write path
```

(The second line only when a crystallization write happened — it is appended by that write path's transaction, not separately.)

## Golden rules

1. **Always read `wiki/index.md` first**, then decide which pages to drill into.
2. **Wikilinks are the citation standard** — do not answer from memory.
3. **Mark (inference) clearly** — let the user know what is AI synthesis vs. direct source statement.
5. **Assess crystallization after every answer** — the triage is the core mechanism for wiki growth and cannot be skipped; the *write* is not yours — approved writes execute under the ingest spec's Crystallize write path.
7. **This skill carries no write rules.** Anything beyond the Crystallize write path (structural merges, renames, deletions, multi-page rewrites) belongs to `/ingest` (governance mode via the `_governance/` queue).

## Anti-patterns (do not do this)

- Answering without reading `index.md`
- Crystallizing automatically (user confirmation is required)
- Crystallizing low-value content (casual Q&A does not belong in `syntheses/`)
- Writing or editing wiki pages under this skill's own rules — the Crystallize write path is the only sanctioned route, and structural changes go to the governance queue instead
