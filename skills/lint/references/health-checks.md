# Lint health-checks (Checks 1–15) — extracted from lint/SKILL.md (WS5)

> Detailed check logic + report-section formats. SKILL.md keeps a 15-row overview + this pointer. §-references unchanged.

## Checks

### 1. Inbox backlog (raw/ items with ingested:false older than 14 days)

```dataview-pseudocode
FROM "raw"
WHERE ingested = false AND file.ctime < date(today) - dur(14 days)
```

→ Report: "raw/ has N items not yet compiled (via /ingest fast / medium / deep) for over 14 days — recommend prioritizing them."

### 2. Stale fleeting notes (writings/fleeting/ items older than 30 days)

```dataview-pseudocode
FROM "writings/fleeting"
WHERE file.ctime < date(today) - dur(30 days)
```

`writings/fleeting/` is a transient zone (per `writings/instructions.md`). Items lingering >30 days are typically either:
- Ready to promote to `wiki/concepts/` or `wiki/syntheses/`
- No longer useful and should be deleted

→ Report: list stale fleeting notes with the recommendation "Consider promoting to wiki/ or deleting."

### 3. Stuck ongoing dialogs (dialogs/ with status: ongoing older than 14 days)

```dataview-pseudocode
FROM "dialogs"
WHERE status = "ongoing" AND last_updated < date(today) - dur(14 days)
```

An ongoing dialog that has not been updated in 14 days is usually either resolved (forgot to flip status) or abandoned.

→ Report: list these dialogs with the recommendation "Consider resolving or continuing the discussion."

### 4. Dead wikilinks

Scan all `[[...]]` links in `wiki/`, `dialogs/`, and `writings/`. Identify:
- Links to non-existent files
- Links to files that have been renamed

**Valid wikilink syntax** (must be handled correctly by the extractor):
- `[[wiki/concepts/foo]]` — bare link
- `[[wiki/concepts/foo|alias]]` — link with display alias (in prose, bullets, headings)
- `[[wiki/concepts/foo\|alias]]` — link with display alias **inside a markdown table cell** (the `\|` is a required CommonMark escape because a bare `|` would break the table column). **Treat as identical to the previous form for link-target purposes; never flag `\|` as a malformed escape.**

**Extraction procedure** (prescriptive — do not improvise):
1. Scan for `[[<target>(\|<alias>)?]]` patterns where `<target>` may contain any character except `]` and bare `|`.
2. When stripping the optional `|alias` (or `\|alias`) suffix, also strip a trailing `\` from the link target. Failure to do this produces phantom dead links like `wiki/X\` that look like real bugs but are extractor errors.
3. Skip links inside fenced code blocks (```` ``` ````) — they are examples, not real references.
4. Skip links inside `verbatim` / quoted dialog content where they may reproduce historical (now-renamed) paths.

→ Report + repair suggestions (pinpoint to file + line number).

**Anomaly heuristic** — if the extractor flags "dead" links but the target files clearly exist on disk, **the extractor has a bug**. Do not propose fixes until the extractor is corrected. Treat the anomaly as a signal about the tool, not about the data.

### 5. Orphan pages (no inbound links)

Pages in `wiki/concepts/` or `wiki/entities/` with zero inbound wikilinks.

An orphan may indicate:
- It really has no references — should it be deleted?
- It should be referenced but is not — missing wikilinks elsewhere

→ Report: list orphans, suggest "Consider adding a link from [[wiki/sources/X]], or delete this page."

### 6. Missing concept pages

Scan `wiki/sources/` and `wiki/syntheses/` for terms that are mentioned but have no corresponding concept/entity page. Detection criteria:
- The same term appears in 3+ pages
- No `[[wiki/concepts/X]]` or `[[wiki/entities/X]]` exists

→ Report: suggest creating these pages.

### 7. Contradiction detection

Find:
- Two pages making different claims about the same concept (e.g. `[[concepts/A]]` says X, `[[syntheses/B]]` says not X)
- A newly compiled source contradicting existing wiki content (already flagged by the ingest pipeline at compile time)

→ Report: surface both sides with citations; let the user decide (update one side / write a synthesis that resolves it).

### 8. Tag health (A6 — propose only; `lint` never writes `tags.md`)

**Three separate actions — keep them distinct:**
1. **Page tag mutation** (applying a tag to a page) is **ingest Stage B's** job, not lint's.
2. **Taxonomy mutation** (editing `wiki/tags.md` itself) — lint **only proposes**; **the `lint` command never writes `tags.md` directly.** Supervised → human confirms, then the edit applies; autonomous → applies via a separate **write-authorized repair path** (`event: lint-repair`) + close-out report, never an inline lint write. **(Allowed for `tags.md` but NOT for `wiki-purpose.md`:** the charter is the scope-standard itself — F-A6, never auto-written even in autonomous mode; `tags.md` is a taxonomy, autonomously updatable through the gated `lint-repair` path. The two have deliberately different sacredness.)
3. **Unreasonable-tag detection** is report-only here; semantic fixes batch through governance / re-distill (below).

Scan all frontmatter `tags` (detection is mechanical; the *fix* is gated per above):
- Tag used 1 time → propose merging into a more general tag
- Tag used 50+ times → propose splitting into finer sub-tags
- Tag not in `wiki/tags.md` taxonomy → propose adding to the taxonomy or renaming to align

→ Report: tag frequency distribution + suggestions (mechanical / frequency layer).

**Semantic tag review (A6.6) — batch, not inline.** Suitability, meaning-level rename, and near-synonym merge are **not** mechanical — lint files each as a **`kind: tag-review`** candidate: `{kind: tag-review, pages[], signal: synonym|mismatch|over-tagged|under-tagged, suggested_action, status}`. These resolve when the affected cluster next enters governance / re-distill (whole-corpus view), never as a one-off inline edit.

### 9. Low-confidence pages

Pages with frontmatter `confidence: low` — recommend prioritizing for review:
- Is there a new source that can raise confidence?
- Should it be deprecated?

### 10. Deprecated patterns / legacy folders

Detect leftover legacy patterns (`topics/`, `daily-notes/`, `raw/inbox/`, etc.) that should no longer exist.

### 11. Stale proposed concepts / entities

Scan all `wiki/sources/` frontmatter for `proposed_concepts: [...]` and `proposed_entities: [...]` fields. These accumulate from ingest runs where the user declined to create a page; they should be revisited periodically.

```dataview-pseudocode
FROM "wiki/sources"
WHERE proposed_concepts != [] OR proposed_entities != []
```

→ Report: list the proposed-but-unbuilt pages with their first appearance, and recommend "promote to wiki/concepts/ now, or remove from proposed list if no longer relevant." Threshold: flag any proposal that has appeared in ≥3 source frontmatters or has been pending for >30 days.

### 12. Article process docs lifecycle

Articles that needed visual companions live as a pair:
- Main draft: `writings/articles/<slug>.md`
- Process folder: `writings/articles/<slug>/` (source-brief, copy-approved, visual-contract, prompts/, qa-notes, _variants/)
- Final media: `assets/articles/<slug>/` (cover, carousel/, 3-layer.svg, logos/, _variants/)

After `status: shipped`, process docs and variants become candidates for cleanup. See `${CLAUDE_PLUGIN_ROOT}/visual-handoff.md` for the workflow.

#### 12a. Process docs promote-or-delete (shipped + 60 days)

```dataview-pseudocode
FROM "writings/articles"
WHERE type = "article" AND status = "shipped"
  AND has_sibling_folder(file.name)
  AND file.mtime < date(today) - dur(60 days)
```

For each shipped article with a process folder older than 60 days post-ship, list the contents and recommend:
- `source-brief.md` → promote pattern to `wiki/concepts/` if reusable; otherwise delete
- `copy-approved.md` → main draft is now single source of truth; delete
- `visual-contract.md` → promote to `wiki/syntheses/visual-contract-pattern.md` if generalizable; otherwise delete
- `prompts/` → promote successful prompts to `wiki/syntheses/prompt-patterns.md`; otherwise delete
- `qa-notes.md` → extract rejection criteria into `EXTEND.md` if reusable; otherwise delete

#### 12b. Variant cleanup (shipped + 30 days)

```dataview-pseudocode
FROM "assets/articles/<slug>/_variants"
JOIN main article at "writings/articles/<slug>.md"
WHERE main.status = "shipped" AND main.shipped_date < date(today) - dur(30 days)
```

Failed/superseded versions kept for visual reference. After 30 days post-ship, recommend deletion unless explicitly marked as positive reference (e.g. v1 visual richness reference). Same rule applies to `writings/articles/<slug>/_variants/` process docs.

#### 12c. Missing process trail (advisory only)

Articles with `status: shipped` that have **no** corresponding process folder. This is **advisory**, not an error — many articles ship without visual companions or process artifacts. Surface as informational so user can decide whether the trail is missing (worth backfilling) or intentionally absent.

```dataview-pseudocode
FROM "writings/articles"
WHERE type = "article" AND status = "shipped"
  AND NOT has_sibling_folder(file.name)
```

→ Report: "N shipped articles have no process folder — confirm intentional vs. missing trail."

### 13. Epistemic page-type lint

Review whether wiki pages respect the `source / concept / synthesis` boundaries in `wiki/instructions.md`. This is a semantic review, not a mechanical verdict; report candidates for human review and do not auto-fix.

#### 13.0 incomplete criteria (hard gate → FAIL, not advisory)

`wiki/instructions.md` defines completion criteria per type — missing any one means the page is **not complete**. These are **hard gates**, a different level from the "under-distilled candidates (advisory)" of 13a–13d below. **Graded by `depth`:**
- A **`depth: deep`** page (claims deep distillation) missing a criterion → reported in the **🚨 Failing (FAIL)** section, explicitly marked failing.
- A **`depth: medium`** page (full pipeline, same-family critic only) missing a criterion → **treated as deep**, reported in the **🚨 Failing (FAIL)** section (medium is real distillation, only its review is weaker — **not** a shallow placeholder).
- A **`depth: shallow`** page (ingest placeholder) missing a criterion → reported as **advisory backlog "pending ingest"**, **not** in the FAIL section (a shallow page does not yet claim completion, so it is not an error).

Per-type hard gate (authoritative in `wiki/instructions.md`; mirrored here):
- `source/`: missing TL;DR / Key claims / source reliability (`confidence` or Limitations) / Limitations
- `concept/`: missing What / Applies-Does not apply / How / Failure modes
- `entity/`: missing `category` / Key facts (each cited) / Relationships
- `synthesis/`: missing Question / Inputs-Scope / Current conclusion / Evidence

Still bound by the golden rule "report only": FAIL is a **report level**, not an auto-fix; repaired only after the user confirms.

#### 13a. Source pages missing evidence payload

Flag `wiki/sources/` pages that appear to have:
- no `## Concrete examples` / `## Concrete examples` / equivalent section despite the raw source containing examples, metrics, case studies, workflows, or named anecdotes
- curator interpretation mixed into TL;DR or key points without being marked as inference / relationship to wiki
- no limitations / open questions for secondary summaries or low-confidence material

Report with:
- source page path
- raw back-pointer
- examples or signals found in raw (show short surrounding context)
- proposed section to add

#### 13b. Concept pages under-distilled

Flag `wiki/concepts/` pages that lack one or more of:
- why the concept matters
- who / when / where it applies
- how it works (mechanism / workflow / decision rule)
- examples when anchor sources contain examples
- failure modes / anti-patterns
- clear boundary with adjacent concepts

Report as "candidate under-distilled concept", not as an error.

#### 13c. Synthesis pages without a new conclusion

Flag `wiki/syntheses/` pages that:
- only summarize multiple sources without producing a new framing, tradeoff, hierarchy, decision, or reusable pattern
- overlap heavily with an existing concept page
- lack evidence examples or rewrite triggers

For each candidate, suggest one of:
- keep as synthesis and add a stronger conclusion/framework
- merge parts into an existing concept
- split concept definition vs cross-source argument

#### 13d. Source / concept / synthesis overlap

Look for pairs where a source TL;DR, concept definition, and synthesis conclusion are nearly identical. This is a signal that examples were dropped from `source`, or abstraction was not added to `concept`, or synthesis did not produce a new conclusion.

Detection can be manual or assisted by text similarity, but any automated similarity output is only a hypothesis. Show representative overlapping lines before suggesting action.

#### 13e. Governance candidates (→ `_governance/` queue → `/lint governance`, this skill — R21)

13a–13d are single-page depth checks. 13e is **cross-page governance**: scan the whole wiki for page-evolution problems and emit **candidates**. Candidates go to the **`_governance/` queue** at the vault root (one candidate per file; the filename is the ID), resolved by **`/lint governance`** (this skill — R21; fast tier skips the debate; medium runs it with a same-family critic; deep adds the cross-family critic + moderator), executed only after human approval. The candidate **schema and lifecycle are defined in the pipeline spec's Governance sub-mode chapter** (`${CLAUDE_PLUGIN_ROOT}/pipeline/distillation-pipeline.md`) — lint is one of the queue's three producers (the others: ingest Comparator filings, Curator manual filings); emit to that schema, do not redefine it here.

Candidate types (eight; lint detects the first six; the last two are mainly filed by the Comparator / Curator, but lint may report them too):
- `merge` — two pages are likely the same concept (similar definition / scope, heavy mutual overlap).
- `rename` — title no longer matches content / premature naming / canonical terminology changed.
- `split` — one page mixes multiple stable sub-concepts (or oversize, > ~200 lines as a soft signal).
- `archive` — content superseded / historical only (including pages marked `deprecated` but still in the index).
- `canonical_conflict` — 2+ active pages for one concept (violates "one concept, one canonical page").
- `scope_drift` — page scope has drifted from its title / original definition.
- `verdict_drift` — execution contradicts an already-approved governance verdict (e.g. a page approved as DEFER got deepened).
- `qualification` — a newly created page never passed an existence-qualification review (does it deserve a standalone page).

**Filing flow (filing ≠ fixing):**
1. lint scans and lists candidates in the report's "🔧 Governance candidates" section first (with line-level evidence).
2. **After user consent**, lint writes the approved candidates as `_governance/G-YYYY-MM-DD-NN.md` files (`provenance: lint` + this report's date). Writing to the queue is *filing work state*, not *modifying knowledge* — `_governance/` is not wiki content, so this does **not** violate golden rule #1 (the wiki itself stays report-only; never merge / split / rename / archive without approval).
3. A candidate is always a hypothesis, not a verdict. The queue holds **two `kind`s** (spec §11.1, R27): **`structural`** = problems *between* pages (13e); **`redistill`** = single-page quality fixes (a 13f prose-voice hit, or a 13a–13d depth gap whose only fix is deeper re-distillation) — exactly one page, no `type`/route/triage. File each with the matching `kind`.

**Triage pre-assessment (mandatory in the report; AI proposes, user batch-confirms):**
For every candidate (including existing `status: open` items already in the queue), the report must give a routing-suggestion table instead of a bare list for the user to puzzle over:

```markdown
| ID | type | pages | suggestion | reason (one line) | suggested route |
|---|---|---|---|---|---|
| G-… | archive | [[wiki/concepts/x]] | fast | marked deprecated; real inbound links = 0 (mechanically counted); route within §12.3 whitelist | delete |
| G-… | merge | [[a]], [[b]] | deep | both pages carry independent argument structures; which survives needs the debate | merge |
| G-… | scope_drift | [[c]] | dismiss | on re-inspection this is single-page → re-file as `kind: redistill` | — |
```

- `fast` (was `speedy`) = admission is the **route whitelist in the ingest spec §12.3** (keep / defer / dismiss / delete-with-zero-real-inbound / pure-title rename with inbound ≤2) — **any content-moving route (merge / source-only / split) is never fast** (floors at `deep`). After the user approves the route it goes **straight to governance Stage B** (still the full write-back contract: link rewrite + index/log + git; only the debate is skipped). Fast outcomes are voidable: any later load-bearing objection reopens them.
- `medium` = the §11.6 debate with a same-family critic only (no cross-family / moderator).
- `deep` (was `debate`) = structurally contested / content-moving; the full cross-family critic + moderator debate. `medium`/`deep` both run via `/lint governance` (this skill).
- `dismiss` = withdrawn (candidate doesn't hold, or belongs to another flow); mark `status: dismissed`.
- **Bundle related candidates** (e.g. a merge + rename on the same page are judged together).

#### 13f. Canonical-prose voice — process language leaked into wiki bodies (R9 / spec §5.15)

A **single-page** corpus scan (sibling of 13a–13d). Hits are filed (after consent) as **`kind: redistill`** candidates in `_governance/` — R27: the "re-distill backlog" is now the `redistill` subset of the queue, not a separate store. Flag wiki page `body` text carrying distillation/campaign/governance **process language** that must never appear in a knowledge page. **Detection = the shared mechanical detector `${CLAUDE_PLUGIN_ROOT}/lib/codename_detector.py`** (single source of truth — the same code as the Stage B pre-write scan, the §5.15 critic gate, and the vault pre-commit backstop; run `python3 ${CLAUDE_PLUGIN_ROOT}/lib/codename_detector.py --all <pages>`). Tiered: HARD tokens (`G-*`/`GAP-*`/`QS-*`/`QB*`/Wave N/this round/round numbers) are real leaks; ambiguous `R*`/`C*`/`D*` are advisory (also legit prose — vitamin D3, C4). Both tiers still need **human confirm** before filing — a page whose *subject* genuinely is the pipeline/governance may name these as knowledge (spec §5.15 exception; or the page carries frontmatter `pipeline_subject: true` — **Stage-B-set only** per conventions.md, not a field any run may self-add).

This systematically surfaces early-ingest pages written before the §5.15 boundary existed. Report under a "📝 prose-voice(→ re-distill)" section; each hit is filed (after consent) as a **`kind: redistill`** candidate (single-page quality fix; spec §11.1). **Advisory** — it blocks nothing; these `redistill` candidates are the re-distill backlog.

### 14. Wiki schema canonical-field lint

Scan frontmatter for legacy field names:
- `source_url:` → canonical `source:`
- `publish_date:` → canonical `published:`

Report where they appear. Do not normalize automatically unless the user asks for schema cleanup, because many source pages may have historical churn. When a page is substantively edited, recommend normalizing that page opportunistically.

**Dateless filename rule (R6, vault-wide):** **all** note filenames — `wiki/`, `raw/`, `dialogs/`, `writings/` — are dateless `<slug>.md`; dates live in frontmatter (`created`/`updated`/`published`/`date`), never in the filename. Mechanical scan: flag any `*.md` (in those four folders) whose basename matches `^\d{4}-\d{2}-\d{2}([T -]|$)` (date or full-timestamp prefix) → recommend rename to the dateless slug + inbound-link rewrite (literal old→new; names may contain spaces/non-ASCII characters/`+`). Authority is `context/conventions.md` (canonical; echoed in `wiki/instructions.md` and each folder's `instructions.md`). *(Legacy `raw/` web-clipper names may still carry spaces/non-ASCII characters after the date strip — that is the separate, future slugification step, not this check.)*

### 15. Vault entry-file drift (CLAUDE.md vs generated AGENTS.md)

`CLAUDE.md` is the only hand-edited vault entry file; `AGENTS.md` is its GENERATED copy (physical file because some sync setups can't follow symlinks). Check they have not drifted:

- Diff the two files **ignoring** (a) the two entry-point lines near the top ("Entry point for any Claude/Codex session…" + the import line) and (b) the `GENERATED` header comment in `AGENTS.md`.
- Any other difference = drift. Report in the governance section with the differing lines shown.
- **Resolution procedure (report it, don't just detect):** regenerate `AGENTS.md` from `CLAUDE.md` — copy the full content, swap the entry-point lines to the Codex equivalents, keep the `GENERATED` header. If `AGENTS.md` contains content `CLAUDE.md` lacks, flag it for the user first (someone hand-edited the generated copy; the edit may need to be ported to `CLAUDE.md` before regeneration overwrites it).

**wiki-purpose charter coverage (advisory, R20 + A7):** cross-check `context/wiki-purpose.md` against the topics in `wiki/index.md` — a topic with pages but **no purpose block** → advise drafting one; a purpose block whose topic has **zero pages** → advise review. **Concept-drift staleness backstop (A7, cheap):** per topic, compare the charter's `updated` (a per-block `updated:` if the block carries one, else the file-level `updated`) against that topic's **newest `concept.updated`** — if concepts moved materially after the charter was last touched, advise reviewing the block (its Scope/Thesis may have drifted from the concept set). This is the timestamp mount that backstops the run-time concept-CRUD self-check (ingest close-out, A7) — it catches drift the human forgot to act on at run time. **Advisory only**, and the lint never edits the charter (it is `curator-manual`-only, F-A6); it only proposes.

