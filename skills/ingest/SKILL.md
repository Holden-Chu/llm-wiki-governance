---
name: ingest
description: "The knowledge-wiki EXTRACTION pipeline skill (the compile/write side). (1) /ingest — deep-ingest ONE note (a file in raw/, dialogs/, or writings/) into a gated wiki proposal via a 5-role pipeline + cross-model critic; use for any ask to compile/ingest a note into the wiki with real depth ('ingest this deeply', 'properly ingest this'). (2) /ingest fast — single-pass shallow compile for simple notes. (3) tiers fast/medium/deep and single-or-batch scope (process a batch / process a batch of notes / cluster campaign) are chosen at kickoff (R25); flow is internal, not a typed command (R21). Stage A is read-only; only the human-approved (or autonomous critic-gated) Stage B writes. Do NOT use for knowledge questions (/query), frontmatter/format normalization (/tidy), health checks AND governance resolution (/lint — incl. /lint governance, which absorbed the governance layer in R21), writing articles, saving a conversation, or ad-hoc single-page edits."
---

# Ingest — the knowledge-wiki pipeline (compile + govern + orchestrate)

The **extraction side** of the user's knowledge wiki — compiling notes into the wiki at three tiers: **fast / medium / deep** (single or batch scope, chosen at kickoff). **Governance resolution moved to `/lint` (R21)**; batch/campaign orchestration is **internal** (R21), not a typed `flow` command. One invariant: **analysis is read-only; only the gated write-back writes** — the human per-item (supervised) or the tier's critic gate (autonomous), §2.

This file only **sequences and gates**. The single source of truth is `${CLAUDE_PLUGIN_ROOT}/pipeline/distillation-pipeline.md` (skill-relative) — **read it first**: §2 Stage A/B iron rule, §5 write gates, §8 handoff contract, §9 orchestrator + Stage B write-back (incl. the Crystallize write path). (§11 governance sub-mode is in this shared spec but executed by `/lint governance`, not ingest — R21.) Role logic lives in the five `ingest-*` role agents (per-runtime adapters: Claude `${CLAUDE_PLUGIN_ROOT}/agents/claude/ingest-*.md`, Codex `${CLAUDE_PLUGIN_ROOT}/agents/codex/ingest-*.toml`, parity via `agent-parity.yaml`). Do not duplicate the doc or the agents here — drift is the enemy.

**Run from the knowledge vault root** (`cwd` = the vault): all `wiki/...`, `raw/...` paths resolve relative to the vault cwd; the reference doc resolves relative to this skill.

Why a pipeline and not one pass: a single read produces a competent-looking summary. Question→Reader→Comparator→Distiller→Critic forces decomposition, anchored extraction, differentiation, and an adversarial cross-model critique before anything is proposed (§1).

## Contents

- **Pipeline at a glance** — extraction phases P0–P6 (start here for the main flow)
- **Preflight** — vault-root gate (every run)
- **Read first** · **Mode overview** · **Shared invariants**
- **Mode: fast** — single-pass → `depth: shallow`
- **Mode: deep / medium** — Execution modes · Review mode · Stage A sequence · Rounds · Deadlock exit · Assemble proposal · Stage B
- **Governance resolution** — moved to `/lint` (R21)
- **Internal orchestration** — kickoff · progress · autonomous close-out · close-out housekeeping · metadata · bootstrap · campaign
- **Failure modes** · **Golden rules** · **Final report**

## Pipeline at a glance — extraction phases P0–P6

> A navigation overlay over the detailed sections below — **not** a renumbering. Each `P` maps to its authoritative location; the `§N.M` pointers are the existing references in `${CLAUDE_PLUGIN_ROOT}/pipeline/distillation-pipeline.md`. Tier is a hard cost ceiling (`fast | medium | deep`, default `deep`, §12).

```
/ingest [source]
  P0  Triage      in: source          gate: triage record (§12.6)        out: tier + route       → §12
  P1  Question    in: source + index                                     out: question.out       → §4 Question row · Stage A seq 1
  P2  Reader      in: source + P1                                         out: reader.out         → §4 Reader row · Stage A seq 2
  P3  Comparator  in: P2                                                  out: comparator.out     → §4 Comparator row · Stage A seq 3
  P4  Distiller   in: P1–P3                                               out: drafts / deltas    → §4 Distiller row · Stage A seq 4
  P5  Critic      tier-branched:  fast = skip · medium = 1 same-family · deep = 2-family + moderator
                  gate: §9.5                                                                       → §7 · Stage A seq 5
  ════ Stage A │ Stage B boundary — iron rule §2 (A = read-only, B = the only writer) ════
  P6  Write-back  in: approved items  gate: human per-item (supervised) │ critic gate + close-out (autonomous)
                                                                                                   → §9 Stage B contract
```

(Governance runs a parallel loop — detect → `_governance/` candidate → triage → debate / whitelist → §11.7 write-back — orchestrated by `/lint governance`, not this skill; see the **lint SKILL**.)

## Preflight — vault-root gate (every run, before anything else)

This skill is **global** but its paths are **vault-relative**, so it is only correct when `cwd` is a knowledge vault root. Verify before running; abort loud if not:

1. **Resolve config + confirm the vault fingerprint.** First run `python3 ${CLAUDE_PLUGIN_ROOT}/lib/vault_meta.py --vault .` and read its resolved summary into context (`config source`/`mode`/`language_label`/`marker`/`folders`/critic policy); if it errors — canonical mode with a missing/invalid `.vault-meta.toml` — **abort loud** (never guess). These resolved values drive this run (the marker here; the Final-report language; the §2 critic gate). Then confirm the cwd has the vault fingerprint — **both** `wiki/instructions.md` and a root instructions file (`CLAUDE.md` **or** `AGENTS.md`) carrying the resolved **vault marker** (`vault.marker`). Missing either → **abort, do not proceed**, with:
   > ABORT: ingest must run from the knowledge vault root (cwd is missing `wiki/instructions.md` + the vault marker). `cd` to the vault root and retry.
2. Never substitute a guessed path or write outside the verified vault. This gate is the earliest of the §9 preflight checks — every write-back re-confirms it.
3. **Subagent-capability detection + authorization (deep extraction only)** — before Stage A, mechanically detect the runtime's mode by tool availability: a spawn-subagent tool present (Claude `Agent`/`Task` → Mode 1; Codex Desktop `spawn_agent` → Mode 2) vs none (`codex exec` CLI → Mode 3). **Log the detected mode.** The standing **multi-agent authorization lives in the vault root instructions** (`CLAUDE.md`/`AGENTS.md` workflows section — the user's voice) — do **not** re-ask per run. **Fail-closed:** if subagents ARE available (Mode 1/2) but no standing/explicit authorization is found, **ABORT and ask once** — do not silently drop to sequential. Mode 3 (no subagent mechanism at all) runs sequential legitimately (the §11.6/Execution-modes fallback), not an abort. Ambiguous capability → fail-closed (ask).
4. **Kickoff confirmation (every run, before Stage A — single OR batch; mechanical, not just prose).** **Tier** (`fast | medium | deep`) and **Review mode** (`supervised | autonomous`) reshape the whole run, so they are **confirmed at kickoff AND recorded as an artifact** — never silently assumed:
   - **Ask (interactive):** surface the resolved defaults **and** the alternatives and get the user's confirm-or-override **before P1** (the R25 questionnaire — `references/orchestration.md`; applies to **every** run, not only batch). **Announcing a default is NOT asking** — present it as a question.
   - **Record (the teeth):** write the outcome into the run ledger — persisted runs (medium/deep) → `_proposals/<run-id>/STATUS.md` carries `kickoff: { tier, review_mode, source: flag|question|headless }`; fast single-pass → the §12.6 triage record carries the same. **Stage B preflight (§9) MUST confirm this record before generating the write-auth — absent (or `source: headless` on an interactive run) → ABORT, do not write.** A skipped gate therefore blocks the write, not merely a prose "MUST".
   - **Headless (tight):** `source: headless` is allowed **only** with explicit `--headless` or CI/cron wrapper evidence (logged as `headless_evidence`); it then uses the resolved config defaults. An **interactive runtime is barred from `source: headless`** — Claude `/ingest`, Codex `$ingest` in Desktop, and any **human-launched `codex exec`** count as interactive (being a CLI does NOT make a run headless). Ambiguous → **fail-closed: ask.** Explicit `--tier` / `--review` flags pre-satisfy the ask (`source: flag`).
   *(A0 hardening — both Claude and Codex orchestrators skipped this while it lived only in the batch/campaign section; mechanism per codex review, see decisions-log #9.)*

## Read first (every run)

1. `${CLAUDE_PLUGIN_ROOT}/pipeline/distillation-pipeline.md` — §2, §5, §8, §9, **§12 (tier triage — every run)**. (§11 governance is `/lint`'s read obligation, not ingest's — R21.)
2. `wiki/instructions.md` — page-type obligations (for **all drafting tiers** — the Distiller/Critic in medium/deep AND the fast orchestrator; the page-type template is tier-invariant).
3. `wiki/index.md` — so the Comparator/Question can name real neighbor pages.
4. **`_campaigns/*/binding-verdicts.md` if present** (§12.5) — the active campaign's verdicts + tier plan. Absent = no campaign = skip silently. **This read is the primary loading mechanism; the SessionStart hook is enforcement redundancy.**

## Mode overview

| Mode | Trigger | Machinery | Write-back contract | Gate before writing |
|---|---|---|---|---|
| **fast** | `/ingest fast [src]` | single pass → same §6 proposal shape | §9 Stage B | **§12.2 five-predicate admission** + per-item Curator approval (no critic) |
| **medium** | `/ingest` (tier at kickoff, R25) | 5 roles + **one same-family** critic, no moderator | §9 Stage B | §9.5 single same-family verdict, then per-item approval (R26) |
| **deep** (default; incl. re-distill) | `/ingest [src]` | 5 roles + two-family critic + moderator | §9 Stage B | §9.5 two-verdict gate, then per-item Curator approval |
| **batch** (a *scope*, not a command) | `/ingest` + batch scope at kickoff (R25) | internal flow orchestration over the tiers above | each tier's contract | each gate belongs to the tier it drives |

> **Governance resolution lives in `/lint governance`** (R21 — moved to lint, which already detected/filed candidates). **flow** is now internal orchestration, **not** a typed command (R21) — batch is a scope chosen at kickoff. `/ingest` itself is **extraction only**.

Trigger notes: with no path, list candidates and let the user pick. Natural-language triggers — extraction: "ingest/compile this deeply", "properly ingest this", "process this batch of notes" (process a batch of notes, → batch scope), weekly maintenance / cluster campaigns (batch scope). Governance phrasings ("process the governance queue", "resolve these candidates", "merge/rename/delete these wiki pages") route to **`/lint governance`**.

## Shared invariants (all modes)

1. **One iron rule, two write-back contracts.** Every mode separates read-only analysis from its gated write-back (§2 — supervised: human per-item; **autonomous: the tier's critic gate + close-out report**). Extraction writes (`fast`/`medium`/`deep`, this skill) follow the **§9 Stage B contract**; governance writes follow the **§11.7 link-network rewrite contract** (executed by `/lint governance`, R21 — not here). During analysis, never touch `wiki/` pages, `index.md`, `log.md`, or the `ingested:` flag. Work-state artifacts **outside** `wiki/` (`_proposals/` per §6, `_governance/` candidates per §11.1) may be persisted — they are state, not knowledge.
2. **Per-item approval, never blanket** (§2 conflict rule 4 — noted as §2.4). In **supervised** mode the approver is the human per item; in **autonomous** mode it is the tier's critic gate + auto-defer of contested items + the close-out report (§2). Either way, "continue / do them all" authorizes *processing*, never a blanket *write*.
3. **Cross-model gate where stated** (§7, §9.5): the **deep tier** (extraction & governance) requires two independent critic verdicts from two different model families + `MODERATOR_RECONCILE`; the **medium tier** requires one **same-family** critic verdict (no moderator); the **fast tier** (extraction single-pass, governance route whitelist) and the **query-initiated Crystallize write path** have no critic gate — they rely on explicit per-item Curator approval (autonomous mode keeps the chosen tier's critic gate and replaces the *human* approval with the close-out report — §2).
4. **Standing duties in every extraction run:** §11.2 Comparator filing — out-of-scope structural findings (duplicate neighbors, drifted titles, routes contradicting a binding verdict) are filed as `_governance/` candidates, never acted on; §11.3 binding verdicts — campaign verdicts load into every run; a contradicting route becomes a `verdict_drift` candidate.
5. **Crystallize mount point:** `/query`'s approved crystallization drafts execute under the spec's **Crystallize write path** (under §9) — ingest owns that contract; query owns only the triage and the draft.

## Mode: fast — single-pass compile → `depth: shallow`

**Admission is governed by §12, not by judgment: the ceiling defaults to `deep`; fast must be EARNED by passing ALL five predicates** (F1 structure whitelist + ~800-word cap; F2 zero NEW pages/tags — discovering a warranted one mid-run **aborts fast and escalates up to the ceiling**; F3 mini-comparator with unambiguous placement; F4 zero contradictions; F5 `why_not_deep` cites evidence per predicate). Produce the §12.6 triage record before proceeding; the run's log entry records tier + why. Upgrades are automatic and free **within the ceiling** (a need above the ceiling → gap candidate, §12.1); silent downgrades never happen (`tier_drift` candidate + ask). Fast outcomes are voidable (§12.1).

One combined pass produces the **same §6 proposal shape** (candidate source page + minimal deltas + conflicts; `Proposed NEW pages` empty per F2) — no 5-role pipeline, no critic gate (invariant 3). **It still drafts on the `wiki/instructions.md` page-type template — the template is tier-invariant (same skeleton + frontmatter as medium/deep, only shallower), so a fast page is format-complete, never a degraded shape; the A3 codename detector still scans every body before write-back (§5.15, all tiers).** Same §9 Stage B write-back. Writes `depth: shallow`. The §11.2 filing duty still applies. (Fast tier replaced a legacy single-pass compile — removed in an earlier version.)

(Either runtime can run ingest; the cross-model critic is then a different family — see Execution modes.)

## Mode: deep — 5-role pipeline → `depth: deep`

**Medium tier (R26) reuses this exact 5-role pipeline** — the only differences: the Critic stage runs **one same-family pass** (no cross-family, no moderator) and Stage B writes `depth: medium`. Everything below applies to both tiers; medium is selected at kickoff (R25) **or** via the §12.2 medium-test at triage (within the ceiling) — never by a *mid-run* downgrade.

Candidates: a fresh source (`ingested: false`) that warrants depth, **or** a **re-distill** target — an already-`ingested: true` source whose wiki page is `depth: shallow` (or has no `depth`).

**Re-distill variant** (already-ingested source): runs as a depth pass — expect heavy overlap (Comparator routes most clusters to `update`/`ignore`; output is update-deltas, rarely a new page); **never re-flip the raw `ingested` flag** (the signal lives on the wiki page's `depth`, decoupled from the flag); re-read affected `concept`/`synthesis` pages and propose deltas to keep them in sync; Stage B sets the deepened pages' `depth: deep`.

### Deep / medium execution detail → `references/orchestration.md`

Execution modes (Mode 1 Claude / 2 Codex spawn_agent / 3 Codex CLI), Review mode (supervised/autonomous), Stage A sequence (5 roles + `_proposals/` persistence), Rounds (cap 2), Deadlock exit (`pre_existing`), Assemble the §6 proposal, Stage B write-back — full detail in `references/orchestration.md`. The contracts themselves live in `${CLAUDE_PLUGIN_ROOT}/pipeline/`: iron rule §2, reject gates §5, handoff §8, orchestrator + Stage B §9.

## Governance resolution — moved to `/lint` (R21)

Governance resolution (resolving the `_governance/` queue — merge / rename / delete / source-only across existing pages, via the §11 debate + §11.7 link-network rewrite) **moved to the lint skill** (R21 — lint absorbed the governance resolution layer; it already *detected/filed* candidates, now it *resolves* them too). **`/ingest` is now pure extraction** (fast / medium / deep). The shared `ingest-*` role agents are still spawned in `mode: governance`, but orchestrated by **`/lint governance`**. See the **lint SKILL** + spec §11. (Only `kind: redistill` single-page candidates come back to `/ingest` as a re-distill — §9 Stage B, §11.1.)

### Internal orchestration (batch / campaign) → `references/orchestration.md`

Kickoff questionnaire (R25), progress substrate (STATUS ledger), autonomous close-out report (R28), close-out housekeeping (A5), metadata policy (A6), bootstrap (R20), cluster/wave campaign structure — full detail in `references/orchestration.md`. Manual-only.

## Failure modes & handling

| Situation | Handling |
|---|---|
| A role's output misses a §8 field | Stop; re-spawn that role; do not synthesize the missing field yourself |
| Distiller returns `INSUFFICIENT-FOR-DRAFT` | Route back to Question/Reader; if the source is genuinely too thin, report and defer (do not pad) |
| Comparator finds no neighbor (first source in an area) | Valid: `neighbors: []`, `differentiation_status: n/a-for-source-only`; do not manufacture a neighbor |
| The cross-family (5b) pass unavailable / errors | Per resolved `critic.gate.cross_family_unavailable`: **block** → report it; never pass on the same-family verdict alone, the cross-model gate is unmet. `downgrade` → proceed at the reduced tier (§12.1). |
| Round 2 still blocking | reject-to-Curator with residuals; human decides |
| A proposed route contradicts a §11.3 binding verdict | Do not apply; file a `verdict_drift` candidate (§11.2) |

## Golden rules

1. **Analysis never writes canonical wiki content; only the human-approved write-back writes it** (§9 Stage B for extraction; §11.7 for governance). Never touch `wiki/` pages, `index.md`, `log.md`, or the `ingested:` flag during analysis. Work-state artifacts outside `wiki/` (`_proposals/`, `_governance/`) may be persisted.
2. **Follow the §8 field/ID contract on every handoff** — labels are the keys.
3. **Two critic passes, different families, always moderated** — never ship a single-model verdict (where the critic gate applies; invariant 3 names the exceptions).
4. **Per-item approval; never a blanket write.** Supervised = the human approves each item; **autonomous** = the tier's critic gate + auto-defer + close-out report replaces the human gate (§2). "Continue / do them all" authorizes *processing*, never blanket *writing*.
5. **Reference, don't duplicate** the doc (§) and the agents — they are the source of truth.

## Final report (in the vault's write-back language — `language.writeback_label`)

```
Ingest complete (Stage A): <source>
Proposal: source page + N concept/entity deltas + M synthesis candidates
Critic: <family-A>=<pass|reject> / <family-B>=<pass|reject> / moderator=<verdict>(rounds: k)
Review checklist:
| note name | action | reason | md to modify | section/field | modification content | gate/status |
|---|---|---|---|---|---|---|
Awaiting your page-by-page approval → Stage B write-back
Open questions / contradictions: ...
```

(Batch runs checkpoint per phase: what changed, what was verified, what remains. Governance-run reports belong to `/lint governance` — see the lint SKILL.)

## Validating this skill (when you change it)

Run one source end-to-end and inspect each handoff (§8 acceptance is in design doc §10). For rigor, eval against the §10 hard cases (thin / multi-topic / contradictory / no-example / heavy-overlap), using a legacy single-pass compile from git history as the comparison baseline — the whole point is deeper, more differentiated pages. (use an eval/benchmark harness for that.)
