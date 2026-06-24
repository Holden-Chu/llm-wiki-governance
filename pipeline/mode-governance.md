# Governance sub-mode — extracted from distillation-pipeline.md (WS3 split)

> Section number §11 preserved as stable anchor; cross-references (§N.M) unchanged — locate files via the Section Map in distillation-pipeline.md.

## 11. Governance sub-mode (wiki → wiki) — v0

Extraction mode (§1–§9) compiles **new material** into the wiki. Governance mode resolves **page-evolution problems between existing wiki pages**: duplicates, drifted titles, superseded pages, canonical conflicts, unexecuted or violated verdicts, and existence-qualification of new pages. Same Stage A/B iron rule (§2). The two-family critic gate (§7, §9.5) applies to the **deep tier** (medium uses one same-family verdict); the fast tier's gate is the Curator's explicit per-candidate route approval instead (§11.4). Different input, routes, and write-back surface.

**v0 scope:** routes limited to what real cases require. `split` / `refactor-to-hub` are deliberately excluded until a real case calibrates them (expected later).

### 11.1 The `_governance/` candidate queue (schema owner: this section)

A working buffer at the **vault root** between detection and resolution. `_governance/` is **not wiki content**: never scanned by /ingest or /query, never wikilinked from wiki pages; one candidate per file, filename = ID. (**Boundary:** campaign state — binding verdicts, tier plans — does NOT belong here; it lives under `_campaigns/<campaign-id>/` with a different lifecycle, §12.5. The queue holds candidates only.)

**Producers (three):** lint semantic scan (§13e of the lint skill), **Comparator filings** during extraction runs (§11.2), and the **Curator** manually. The queue decouples detection from resolution: different sessions, different runtimes, different cadence.

**Candidate file** — `_governance/G-YYYY-MM-DD-NN.md`:

```yaml
---
id: G-YYYY-MM-DD-01            # filename = ID
kind: structural | redistill  # structural = a between-page problem (full schema below);
                              # redistill = a single-page quality fix (one page; no type/route/triage/debate)
type: merge | rename | split | archive | canonical_conflict | scope_drift | verdict_drift | qualification
                              # structural only — omit for redistill
pages: ["wiki/concepts/a", "wiki/concepts/b"]   # structural: 2+; redistill: exactly one
provenance: lint | ingest-comparator | curator   # + source ref (lint report date / run log entry / dialog)
filed: YYYY-MM-DD
status: open | triaged-fast | triaged-medium | triaged-deep | resolved | dismissed
                              # redistill skips triaged-*: open → resolved | dismissed
suggested_route: keep | rename | merge | delete | source-only | defer   # structural only — §11.5 vocabulary;
                                                                        # omit when the filer can't suggest one, and ALWAYS for redistill
                                                                        # (the tier — fast/medium/deep — is the triage call, not this field)
---
## Evidence          ← line-level: which pages, which lines, which log/proposal entries (show-the-line rule)
## Resolution        ← filled at Stage B: route taken + log.md ref (redistill: "re-distilled" + the run-id)
## Debate artifacts  ← structural medium/deep only: the §6-style proposal + the tier's verdict(s) (deep: both families + MODERATOR_RECONCILE; medium: one same-family),
                       persisted so triage → debate → Stage B can restart across sessions/tools
```

`type` is the **problem class**; `route` is the **disposition** — one candidate's resolution may use any route (e.g. a `qualification` candidate may resolve to `keep`). A candidate is always a **hypothesis, not a verdict**.

**Two `kind`s share the queue (R27) — separated by the `kind` field, not by living in different folders:**
- **`structural`** — a problem *between* pages (the full schema above). Triaged to a tier, may debate, resolves via the **§11.7 link-network rewrite** contract.
- **`redistill`** — a *single-page* quality problem (an early-ingest page failing §5.15, surfaced by the R9 corpus lint or a B2 deadlock exit). **Exactly one** `pages` entry; **no** `type` / `suggested_route` / triage / debate — the entire between-page machinery is skipped. It resolves by **re-ingesting that one page through §9 Stage B** (`distill-stageb`, extraction-like — **never** §11.7). Lifecycle `open → resolved` (no `triaged-*`). lint / Dataview filter by `kind`. **Failure terminal (F-A9):** if the re-distill itself still fails, do **not** loop — leave the page as-is and log `redistill-failed: <reason>`; repeated failures escalate to the human.

**Lifecycle:** *structural* — `open` → triage → (`triaged-fast` | `triaged-medium` | `triaged-deep` | `dismissed`) → resolution → **file deleted**. *redistill* — `open` → `resolved` (re-distilled) | `dismissed` → **file deleted**. The audit record survives in `log.md` either way (same pattern as `_proposals/`).

### 11.2 Comparator filing rule (a duty of extraction mode)

During an **extraction** run, when the Comparator (or the orchestrator on its behalf) finds a structural problem **outside the run's scope** — two existing pages duplicating each other, a neighbor whose title no longer matches, a proposed route that would contradict a binding verdict (§11.3) — it must **file a candidate instead of acting**: emit the finding as a queue entry (`provenance: ingest-comparator` + run reference), and keep the run's own deltas within scope. Never silently skip; never act out of scope. **Autonomous mode (R28):** the same filing happens **automatically** — but the orchestrator first **validates the candidate is complete** (`id` / `kind` / `pages` / `provenance` / `filed` / `status: open`; plus `type` for `kind: structural` — a `redistill` candidate omits `type`/`suggested_route`, §11.1); an incomplete one is **reported, not filed**. The close-out report lists every auto-filed candidate and the flow prompts after the run whether to act on them.

### 11.3 Binding verdicts (campaign context)

When a cluster campaign has **human-approved ontology verdicts** (e.g. a page approved as `DEFER` / `DELETE` / `source-only`), they are written to **`_campaigns/<campaign-id>/binding-verdicts.md`** at flow P2 approval — together with the per-note **tier plan** — and loaded into **every** run in the campaign via the Read-first step (full loading rules, file lifecycle, and absent-file behavior: §12.5). Any route that would contradict a verdict is **not applied** — it becomes a `verdict_drift` candidate; a tier deviation becomes a `tier_drift` candidate (the Curator may have changed their mind, but that is the Curator's call, made at triage, not the pipeline's).

### 11.4 Triage (AI proposes, Curator batch-confirms)

For every `open` candidate, the triaging agent (usually lint at report time, or the governance orchestrator) produces a routing-suggestion table: per candidate `fast | medium | deep | dismiss` + a one-line reason + a suggested route, with **related candidates bundled** (one page's merge + rename judged together). The Curator confirms in batch. **(Tier vocabulary is unified with extraction — §12: `fast` = no critic, `medium` = same-family critic, `deep` = cross-family + moderator. The pre-unification governance names map `speedy → fast`, `debate → deep`.)**

- **fast** (was `speedy`) — admission is a **route whitelist, not a vibe of "uncontroversial"** (§12.3): only `keep` / `defer` / `dismiss` / `delete` with zero real inbound links / pure-title `rename` with inbound ≤2. **Any content-moving route (`merge`, `source-only`, `split`) is never fast** — it floors at `deep` (§12.3 / R19 B3). No critic; the gate is the Curator's explicit per-candidate route approval — **autonomous mode replaces that approval with the whitelist itself + the close-out report** (F-A2). Then the **full Stage B contract** (§11.7). Fast outcomes are voidable per §12.1.
- **medium** — the §11.6 multi-agent debate with a **same-family critic only** (no cross-family, no moderator); then per-item Stage B approval. For when the Curator wants review short of cross-family; never below a route's mandatory floor (content-moving still → deep).
- **deep** (was `debate`) — structurally contested / content-moving. Runs §11.6 with the full **two-family critic + moderator** gate, then per-item Stage B approval.
- **dismiss** — candidate doesn't hold or belongs elsewhere (e.g. a structural framing that on inspection is a single-page issue → re-file as `kind: redistill`). Mark `status: dismissed`; file may be deleted after a log.md note.

### 11.5 Routes — v0 vocabulary and exact semantics

| Route | Semantics | Write-back surface |
|---|---|---|
| `keep` | Page survives as-is (qualification passed / drift accepted as new truth). Record the verdict; **no wiki write** beyond an optional `last_reviewed` bump. | candidate Resolution + log.md |
| `rename` | Same concept, wrong title. New slug; **old title appended to `aliases`**; all inbound links rewritten; index updated. | page file + every inbound-link holder + index/log |
| `merge` | Two pages are one concept. **The approval must name the survivor AND whose argument structure is preserved** (never auto-blend). Approved content moves into the survivor; survivor gets `supersedes` + old title in `aliases`; the absorbed page is deleted; inbound links rewritten to the survivor. | survivor + absorbed page + inbound links + index/log |
| `delete` | Page removed outright (this pipeline allows true deletion — git history is the archive; no graveyard folders). Inbound links rewritten to a named successor **or** demoted to plain text, per approval. | page + inbound links + index/log |
| `source-only` | Content doesn't merit a standalone concept/synthesis; salvageable material moves to the relevant `source` page section(s); the standalone page is deleted as in `delete`. | source page(s) + deleted page + inbound links + index/log |
| `defer` | Explicitly re-queued: candidate stays with a **named re-open condition** (e.g. "revisit next cycle"). No wiki write. | candidate status + log.md |

(`archive` as a *route* = `delete` semantics with `superseded_by` recorded on a successor, used when an external reference must keep resolving; default to `delete` unless the Curator asks otherwise.)

### 11.6 Deep / medium tier (the multi-agent debate) — the five roles, remapped

Same roles, same stances, governance framing. **Execution: spawn the dual-mode `ingest-*` role agents with `mode: governance` as the first input line** — each agent carries its own governance I/O contract (the table below is the authoritative mapping the agents implement). Multi-agent execution is mandatory where the runtime supports subagents: a single session playing all five roles shares one context window — no information isolation between roles, no fresh-eyes decomposition — and produces checklist-grade debates. **Fallback only** for runtimes with no subagent mechanism (e.g. Codex CLI): in-session sequential phases producing the same named artifacts, with both critic passes external (the Mode-3 pattern). The **critic gate follows the tier** either way: **deep** = same-family pass + cross-family analyzer + moderator (§7); **medium** = same-family pass only (no cross-family, no moderator — aligns with extraction-medium, F-A2); cap 2 rounds (§9.2) for both. (`fast` governance never reaches §11.6 — it is the mechanical route whitelist, §12.3.)

| Role | Extraction job | Governance job |
|---|---|---|
| Question | what must THIS page answer | what decision must this debate answer; what would have to be true for each route; sufficiency check on the evidence in the candidate(s) |
| Reader | claim inventory from ONE source | anchored claim inventory **per candidate page** (R-IDs scoped per page) + each page's anchor sources re-read; no prior-knowledge backfill |
| Comparator | differentiate vs existing wiki | overlap / boundary / contradiction map **between the candidate pages** (its native skill — this is why governance reuses the pipeline) |
| Distiller | route clusters + draft pages | per-candidate **route proposal + execution plan**: survivor, content moves, full inbound-link rewrite list, frontmatter ops |
| Critic | break the draft against §5 | break the route: does the evidence support it; does the execution plan lose load-bearing claims; are the §5.8 boundaries still stated somewhere after the move; is any link rewrite lossy |

Handoff: candidates keep their `G-*` IDs through all artifacts; other IDs follow §8. Debate artifacts are **persisted into the candidate file** (§11.1) so the flow can resume in another session or runtime.

### 11.7 Stage B — link-network rewrite contract (extends §9 Stage B)

All tiers (`fast` / `medium` / `deep`) share this contract. Batch = one or more approved candidates executed together; **one vault git commit per batch is the rollback unit** (in addition to preimage rollback within the run).

1. **Preflight (abort on any mismatch):** vault-root gate; candidate `status` is triaged + route approved by the Curator; re-read every page in `pages` **and every inbound-link holder** (fresh `grep` scan over `wiki/`, `dialogs/`, `writings/` — skip fenced code blocks and verbatim dialog quotes per the lint extractor rules); capture preimages of all files to be touched + `index.md`/`log.md`. **Last preflight act: generate the write-authorization artifact (§3, `event: governance-stageb`; manifest = pages + every inbound holder to be rewritten + `index.md` + `log.md`)**.
2. **Execute per route** (§11.5 surfaces): content moves first, then frontmatter ops (`aliases` / `supersedes` / `superseded_by` / `deprecated` / `updated`), then inbound-link rewrites, then deletions.
3. **Index/log:** refresh `index.md`; append `log.md` — entry names the candidate IDs, routes, approvals, the tier, and the tier's verdicts (`deep` = both critic verdicts + moderator; `medium` = the same-family verdict; `fast` = the route approval / autonomous whitelist note).
4. **Candidate closure:** fill `## Resolution`, set `status: resolved`, **delete the candidate file** (audit survives in log.md).
5. **Verify:** run a dead-link scan over the touched link graph; any new dead link = the transaction failed. **Delete `.write-auth.json` as the batch's final act** (§3; also after a rollback).
6. **Failure → full rollback** from preimages (restore pages, undelete, revert index/log); candidate stays triaged; report what broke.

### 11.8 Acceptance (governance v0)

- After any governance batch: **zero new dead links** (lint verify) and every touched page still passes its type's hard gate.
- Every executed action traces to a candidate ID + an explicit Curator approval recorded in `log.md`.
- **Deep-tier** resolutions carry **two-family critic verdicts + `MODERATOR_RECONCILE`** before Stage B (the §9.5 gate); **medium-tier** resolutions carry a **single same-family critic verdict** (no cross-family, no moderator — F-A2); **fast-tier** resolutions carry the Curator's explicit route approval (or, in autonomous mode, the route whitelist + close-out report).
- Extraction runs file candidates instead of acting out of scope (§11.2) — observable by checking run logs against queue entries.

---

