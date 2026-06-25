# wiki/ — AI-Curated Knowledge (Flat)

The compiled, cross-linked, queryable knowledge layer. **AI owns this folder entirely** — AI creates, updates, cross-references. You read.

Following the LLM-Wiki convention: **flat structure**. No topic partitioning at the folder level. Topic is a frontmatter property.

## Contents

- **Page-body language contract** — the write-back language (read every ingest run)
- **The Four Types** — sources · concepts · entities · syntheses
- **Special files** — index.md · log.md · tags.md
- **Active topics** — your controlled topic vocabulary (you define it)
- **Governance fields** — page-state frontmatter (confidence · last-reviewed · depth · review-mode); page-evolution trail; `_governance/` · `_campaigns/`
- **Frontmatter schema by type**
- **Page content rules** — page-type boundary · wiki-native prose · per-type required content + completion hard-gates
- **Wikilinks** · **index.md / log.md format** · **adding a topic** · **what does NOT go in wiki/**

## Write-back language

Wiki page **bodies, headings, and metadata** are written in the language configured as `language.writeback_label` in your `.vault-meta.toml` (the loader resolves it at preflight; e.g. `English`). Three boundaries:

- **Quoted source material keeps its original language**, verbatim — never translate a quote.
- **Technical terms and proper nouns stay inline** in their original form (`prompt`, `Stage B`, `MapReduce`, product / person / company names). Do not force-translate them.
- This is a **per-run content contract** — the Distiller writes to it, the Critic checks it. **Do not drift** to the runtime's language even when the source note or the model runtime differs from the configured write-back language. (This file is read every ingest run, so the rule lives here rather than only in the root instructions file.)

## Sub-folders (the Four Types)

Each represents a distinct epistemic mode:

| Folder | Answers | One page = | Created when |
|---|---|---|---|
| `sources/` | "Who said what when" | One `raw/` capture's distillation | Compiled from a `raw/` item (`/ingest`, any tier) |
| `concepts/` | "What does this abstract idea mean" | One concept / framework / term | A concept appears in 2+ sources, OR the user explicitly creates it |
| `entities/` | "What is this specific thing" | One person / company / product / place | An entity is referenced and worth tracking |
| `syntheses/` | "What do I conclude" | One cross-source argument / comparison / decision | A query yields a stable conclusion worth preserving (user confirms) |

> **Provenance:** `sources/` pages are distilled from `raw/` captures (the `raw:` back-pointer). A `dialogs/` or `writings/` note is ingested into the *other* types — `concepts/` / `entities/` / `syntheses/` (e.g. a resolved dialog promotes to `syntheses/`) — so a source page's `raw:` back-pointer always resolves.

## Special files at this level

| File | Purpose | Maintained by |
|---|---|---|
| `index.md` | Content map: every wiki page with a one-line summary, organized by type. **AI's first read on any query.** | AI updates on every compile |
| `log.md` | Mechanical audit log: compile / governance / query / lint / tidy events with timestamps | AI appends on every operation |
| `tags.md` | Tag taxonomy — controlled vocabulary | AI proposes new tags; user confirms |

## Active topics (controlled vocabulary)

**Define your own topics here.** The `topic:` frontmatter on every wiki page must come from this list. Adding/removing a topic is a deliberate decision (the AI talks to you first). Format — one bullet per topic with a short scope description:

```
- <topic-slug> — what belongs under this topic
- <topic-slug> — ...
```

Keep the list small and intentional; promote a topic to "active" only when there are enough pages to justify it (a common threshold is 5+ `raw/` items or pages that would belong to it). See **Adding a new topic** below and the onboarding guide.

## Governance fields (shared by all four types)

These few frontmatter fields manage a page's *state*, not its content. Keep them minimal — content lives in prose sections (golden rule: wikilinks / prose primary, properties supplementary).

| Field | Values | Meaning | Required? |
|---|---|---|---|
| `confidence` | high / medium / low | how much to trust this page's content | recommended-required (all four types) |
| `last_reviewed` | YYYY-MM-DD | the date content was last verified still-correct (≠ `updated` = last edited) | optional; updated on re-distill / review |
| `depth` | shallow / medium / deep | distillation depth, **also encoding gate strength**: `shallow` = fast tier (no critic); `medium` = same-family critic; `deep` = cross-family critic + moderator. `shallow` (or absent) = re-distill candidate | carried over |
| `review_mode` | supervised / autonomous | how this page is written back: `supervised` = human approves per item; `autonomous` = auto-write after the critic gate passes (auditable after the fact / git revert) | optional; set only on an autonomous run |

> **No separate `gate` field.** `depth` already encodes gate strength (none / same-family / cross-family). A **downgraded medium** (chose `deep` but the cross-family critic was unavailable) records `downgraded_from: deep` + the reason in `log.md` / STATUS, **not** in frontmatter — frontmatter shows only `depth: medium`.

**Deliberately NOT universal:**

- **`status`** stays *type-specific* — it is the lifecycle field for `synthesis` (`ongoing | resolved`) and for dialog / fleeting / spec / article notes. `source` / `concept` / `entity` do **not** carry `status`: they are not things that "get finished or expire"; express maturity with `confidence` and depth with `depth`.
- **`contested` is NOT a field** — when sources conflict, write it into prose: the concept's **Open Disputes / Contested** section or the synthesis's conflict section, stating clearly "with whom, on what axis". A boolean cannot carry that.

**Page evolution (evolution trail, minimal set)** — when a page is renamed / merged / archived, leave a traceable trail so a future agent doesn't treat an old page as the current node:

- `aliases: [...]` — keep old names / synonyms after a rename.
- `superseded_by: "[[wiki/.../new-page]]"` — this page is superseded by a new page (the archive / merge destination).
- `supersedes: ["[[wiki/.../old]]", ...]` — which old pages this page supersedes.
- `deprecated: true` — this page is no longer the current node (index / query should down-rank it).

Principle: **a concept may have only one canonical page** (the filename is canonical). **Filename rule: a canonical wiki page is always `<slug>.md`, with no date prefix** (dates go in frontmatter `created` / `updated`; slug is lowercase-hyphenated). `lint` mechanically catches wiki filenames starting with `^YYYY-MM-DD-` and proposes a rename + inbound rewrite. The full rename / merge / split record goes in `log.md`. Semantic-level merge / split / rename / archive decisions go through **governance mode** — candidates are filed to the queue, debated or fast-tracked, human-approved, then written back (see the pipeline spec's Governance sub-mode chapter).

**`_governance/` queue (vault root)** — the working buffer between detection and resolution:

- One candidate per file (`_governance/G-YYYY-MM-DD-NN.md`); the underscore folder is **not wiki content** — never scanned by ingest/query, never wikilinked from wiki pages.
- Producers: lint semantic scan, ingest Comparator filings (out-of-scope structural findings during extraction), Curator manual filings.
- Lifecycle: `open` → triage (`triaged-fast` | `triaged-medium` | `triaged-deep` | `dismissed`) → resolution → **file deleted**; the audit record survives in `log.md`.
- Schema + routes are owned by the pipeline spec's Governance sub-mode chapter; this file only records the convention's existence.

**`_campaigns/<campaign-id>/` (vault root)** — campaign state (binding verdicts + per-note tier plan), written at campaign approval, loaded by every run's Read-first, lives until closure then archived. **Not** queue content; not wiki content. See the pipeline spec's tier chapter.

## Frontmatter schema by type

### sources/
```yaml
---
title: ...
type: source
topic: ...
tags: [...]
created: YYYY-MM-DD
updated: YYYY-MM-DD
raw: ../raw/<filename>            # back-pointer to original
author: ...
source: ...
published: ...
sources: []                      # empty for source pages
confidence: high | medium | low  # how reliable is this source (recommended-required)
depth: shallow | medium | deep   # shallow = fast (no critic), medium = same-family critic, deep = cross-family + moderator
last_reviewed: YYYY-MM-DD         # optional: last verified still-correct
---
```

Canonical fields are `source:` and `published:`.

### concepts/
```yaml
---
title: ...
type: concept
topic: ...
tags: [...]
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: ["[[wiki/sources/...]]"]   # required; if no source, mark `(folk-knowledge)` in body
aliases: []                        # alternative terms (incl. old names / synonyms)
confidence: high | medium | low    # recommended-required
evidence_class: primary | secondary-summary | mixed   # optional; also valid on sources/
depth: shallow | medium | deep   # `depth: shallow` (or absent) marks a re-distill candidate
last_reviewed: YYYY-MM-DD   # optional
---
```

### entities/
```yaml
---
title: ...
type: entity
topic: ...
tags: [...]
category: person | brand | place | product | event
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: ["[[wiki/sources/...]]"]
confidence: high | medium | low   # optional
depth: shallow | medium | deep             # shallow = prose intro (fast tier); deep = atomic-facts + relationships
last_reviewed: YYYY-MM-DD          # optional (entities go stale fastest — encouraged)
---
```

### syntheses/
```yaml
---
title: ...
type: synthesis
topic: ...
tags: [...]
created: YYYY-MM-DD
updated: YYYY-MM-DD
sources: ["[[wiki/sources/...]]", "[[wiki/concepts/...]]"]   # required, multi-source
status: ongoing | resolved   # synthesis-specific lifecycle (not shared governance)
confidence: high | medium | low
depth: shallow | medium | deep        # shallow = query-crystallized; deep = distilled
last_reviewed: YYYY-MM-DD     # optional
---
```

## Page content rules

> **Completion criteria are hard gates, graded by `depth`**: under each type, missing any one of the marked completion criteria counts as **incomplete**.
> - A **`depth: deep`** page: `lint` reports **FAIL**, the `ingest` write gate blocks write-back.
> - A **`depth: medium`** page: completeness is **treated as deep** — `lint` reports **FAIL**, the write gate blocks it (medium is real distillation, only its review is weaker — **not** a shallow placeholder).
> - A **`depth: shallow`** page: missing items are reported only as **advisory backlog (to deepen)**, **not FAIL** — a shallow page hasn't claimed completion yet.
> Other required sections that are not completion criteria: missing them is always advisory.

### Page-type boundary

Use page type to preserve epistemic distance:

| Type | Primary job | Must not become |
|---|---|---|
| `sources/` | Preserve what one source said, including concrete examples and limits | A hidden synthesis where curator conclusions are mixed into author claims |
| `concepts/` | Explain one reusable concept / framework / term | A source summary or a broad multi-source decision memo |
| `entities/` | A queryable data card for one named thing | A prose biography with no atomic facts / relationships |
| `syntheses/` | State your current cross-source conclusion, tradeoff, comparison, or decision | A longer concept page with no new framing |

When unsure:
- "what is this term and how does it work?" → `concepts/`.
- "what did a captured source (article / transcript / clipping) say?" → `sources/`.
- "who / what is this named thing?" → `entities/`.
- "what do I conclude after comparing sources or concepts?" → `syntheses/`.

### Wiki-native prose (no pipeline/process language)

A page body states **knowledge**, never **pipeline process**. Do NOT write distillation/governance process language into a canonical body — round numbers, candidate/cluster/claim IDs (`C*` / `G-*` / `D*` / `R*` / `GAP-*`), route rationale, "this run / Wave N", or curator-decision narrative. That belongs in `log.md` and the proposal, not here. Phrase knowledge directly ("WHEN <condition> THEN <do/expect> BECAUSE <mechanism>", "its failure mode is …"). **Exception (not a violation):** a page whose *subject* genuinely is a pipeline/process may name these terms as knowledge — the test is "would a reader querying this topic need this sentence?". Enforced by the shared mechanical detector `${CLAUDE_PLUGIN_ROOT}/lib/codename_detector.py` — tiered: HARD tokens (`G-*` / `GAP-*` / `QS-*` / `QB*` / `Wave N`) block; ambiguous `R*` / `C*` / `D*` are advisory (they also occur in legit prose) — running at ingest (blocking), Stage B pre-write (all tiers), the lint corpus scan, and the vault pre-commit hard backstop.

**Source-page sub-pattern (the most-missed blind spot).** The trap usually hides in a `source` page's **Limitations / Open-questions / cross-ref**, where sentences *look* like knowledge. The sharp test is **vocabulary**: state gaps/boundaries in **domain vocabulary** ("doesn't cover X", "the boundary for Y is Z") = keep; the moment it turns into **process vocabulary**, rewrite and move it out:
- "**not yet updated** [[some-page]]", "**should be filed under** [[some-page]]" → write page maturity into frontmatter (`confidence` / `evidence_class`) + `log.md`, not the body.
- "X is a **curator inference**, don't attribute it to the author" → that's a Stage-A provenance note for the proposal, not a sentence a reader needs.
- **Cross-ref direction**: a cross-ref may only point outward **as knowledge** ("see [[X]] for <topic>"); it must not smuggle in routing/governance judgments ("that belongs in [[X]]", "under governance review").

**The fix is class-level.** Once the detector fires it is a **class finding**, not a single-sentence fix: in one round the Distiller sweeps **every section of the page** for the same pattern.

### sources/

Source pages answer: **who said what, in what context, using what examples, with what limits**.

Required content:
1. **TL;DR** — 3–5 sentences in the write-back language.
2. **Key claims** — bullets with wikilinks. Mark the claim type when useful:
   - `(direct claim)` — the source explicitly says it.
   - `(author opinion)` — the source argues or evaluates.
   - `(metric)` — the source gives a number, benchmark, date, or scale.
   - `(example)` — the source gives a case, scenario, anecdote, or operational detail.
   - `(curator inference)` — AI/owner interpretation of why this matters.
3. **Concrete examples / cases** — required when the raw source contains examples. Do not drop named cases, metrics, failure modes, workflows, or analogies that make the idea usable later.
4. **Verbatim quotes worth preserving** — original language, short excerpts, with `>`.
5. **Relationship to existing wiki** — `strengthens / extends / contradicts / limits` with explicit wikilinks.
6. **Limitations / Open questions** — what the source does not prove, what is second-hand, what needs follow-up.

**Completion criteria (hard gate — missing any one = not complete):**
- missing TL;DR
- missing Key claims
- missing source-reliability assessment (fill `confidence`, or explain it in Limitations)
- missing Limitations / Open questions

Rules:
- Curator interpretation must be clearly marked as relationship / inference.
- Do not collapse all examples into an abstract definition; examples are often the reusable payload for future synthesis.
- A source page must not smuggle in cross-source conclusions; to compare multiple sources → that's `syntheses/`.

### concepts/

Concept pages answer: **why / what / who / when / where / how** for one reusable idea.

Required content:
1. **What** — one-sentence definition.
2. **Why** — what problem this concept solves or clarifies.
3. **Who / When / Where** — who uses it, when it applies, in what context.
4. **How** — mechanism, workflow, decision rule, components, or operating model.
5. **Examples** — required if anchor sources contain concrete examples; use only representative examples.
6. **Applies / Does not apply** — scope boundary.
7. **Failure modes / anti-patterns** — how to know the concept is being misused.
8. **Adjacent concepts** — contrast with neighboring concepts; state the boundary, not just "related".
9. **Open Disputes / Contested** (optional) — live disputes the concept touches; each entry = the dispute + ≥2 named poles + the axis that decides which pole applies.
10. **Anchor sources** — 3+ wikilinks when possible. If based on one source, state that limitation and keep confidence appropriate.

**Completion criteria (hard gate — missing any one = not complete):**
- missing What (one-sentence definition)
- missing Applies / Does not apply (scope boundary)
- missing How (mechanism)
- missing Failure modes (anti-patterns)

> Items 6 and 7 are about "**when this concept should not be used**" (scope boundary), **not "whether this concept has expired"**. A concept page does not expire with time. Old names / synonyms go in `aliases`.

Rules:
- A concept should abstract across sources. If it rewrites one source's TL;DR, it is under-distilled.
- If the main value is a cross-source conclusion or decision, promote that part to `syntheses/`.

### entities/

Entity pages are a **data card** for one named thing (person / company / product / model / org), **not a prose biography**. The payload is queryable facts.

Required content:
1. **One-sentence positioning**.
2. **Key facts — as atomic facts**: one per line, each with a source; timestamp the ones that change:
   ```
   ## Key facts
   - Founded 2012 (source: [[wiki/sources/...]])
   - Headquartered in <city> (source: ...)
   - Launched its 3rd-gen product in 2024 (source: ..., as_of 2024)
   ```
   Why atomic: only this way can an entity support cross-page comparison, staleness detection, and timeline.
3. **Relationships** — list relationships to other entities / concepts (e.g. `competitor: [[...]]`, `parent: [[...]]`).
4. **Timeline** (optional, for events / evolutions).

**Completion criteria (hard gate — missing any one = not complete):**
- missing `category`
- missing Key facts (each with a source)
- missing Relationships

Rules:
- No impression-style descriptions with no time boundary or source. Every fact must trace to a source.
- `last_reviewed` matters most for entities — they go stale fastest.

### syntheses/

Synthesis pages answer: **what do I now conclude after comparing multiple sources, concepts, dialogs, or writings?**

Required content:
1. **Question** — the specific question this synthesis answers.
2. **Inputs / Scope** — which pages were compared, and what is in / out of scope.
3. **Current conclusion** — mark `(inference)` for AI/owner-derived claims not directly stated by sources.
4. **Comparison / conflict / hierarchy** — what is similar, different, complementary, contradictory, or layered.
5. **Transferable framework** — the reusable model, lens, decision rule, or taxonomy produced by the comparison.
6. **Evidence** — cite all claims with wikilinks; include only the most important examples.
7. **So what / why it matters** — the actionable implication: what decision it changes, what scenario it applies to. Write the general implication if there is no specific one — **do not match against any personal profile**.
8. **Rewrite triggers / Open questions** — what new evidence would change the synthesis.

**Creation threshold (meet at least 2; otherwise just update an existing concept):**
1. involves 3+ sources;
2. involves 2+ concepts / entities;
3. produces a new comparison dimension;
4. can directly support a concrete decision.

**Completion criteria (hard gate — missing any one = not complete):**
- missing Question
- missing Inputs / Scope
- missing Current conclusion (thesis)
- missing Evidence (conclusion ↔ evidence correspondence)

Rules:
- A synthesis is not a multi-source summary. It must produce a new framing, decision, tradeoff, hierarchy, or reusable pattern.
- If a synthesis overlaps heavily with a concept, clarify the split: concept = term/mechanism; synthesis = cross-source argument/decision.

## Wikilinks

Prefer **absolute paths**: `[[wiki/concepts/<slug>]]`, `[[wiki/entities/<slug>]]`.
Use display text for readability: `[[wiki/concepts/<slug>|display text]]`.

## When AI updates `index.md`

Every ingest, every new wiki page, every page update. Format:

```markdown
# Wiki Index

> Auto-maintained by the ingest / query / lint skills. Do not hand-edit.

## Sources (most recent first)
- [[wiki/sources/<slug>]] — one-line summary (topic: <topic>)
- ...

## Concepts (alphabetical)
- [[wiki/concepts/<slug>]] — one-line summary (topic: <topic>)
- ...

## Entities
- ...

## Syntheses
- ...
```

## When AI appends `log.md`

Every ingest, query, lint. Grep-friendly format:
```
## [YYYY-MM-DD HH:MM] ingest | <slug> | created A,B; updated C,D
## [YYYY-MM-DD HH:MM] query  | <topic> | answered; saved synthesis: <slug>
## [YYYY-MM-DD HH:MM] lint   | found N dead links, M orphans, K backlog items
```

## Adding a new topic to the active list

1. Verify there are enough `raw/` items or `wiki/` pages that would belong to it (a 5+ threshold is a good default).
2. Update this file's **Active topics** list.
3. Update the root instructions file (`CLAUDE.md` / `AGENTS.md`) folder map if needed.
4. Future ingests can use the new topic.

## What does NOT go in wiki/

- Original sources → `raw/`
- Conversations → `dialogs/`
- Your drafts → `writings/`
- Identity / about-you → `context/`
