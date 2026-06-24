# Ingest orchestration detail — extracted from ingest/SKILL.md (WS5)

> Deep-tier execution (modes/sequence/rounds/deadlock/Stage B) + internal batch/campaign orchestration. SKILL.md keeps navigation + pointers. §-refs resolve to ${CLAUDE_PLUGIN_ROOT}/pipeline/ (see Section Map there).

## Deep / medium execution detail

### Execution modes (who drafts, who critiques) — §9 item 3 (noted as §9.3)

The pipeline is tool-neutral; the runtime picks a mode. The Critic stage always runs **two independent passes on two different model families** plus a moderator. Families: `codex-analyzer`, `claude-analyzer`, `gemini-analyzer` (Antigravity `agy`, legacy `gemini` per its adapter rules). Rule: whoever drafts, pick a **different family** for the cross pass.

- **Mode 1 — Claude Code (native subagents):** spawn the 5 `ingest-*` subagents; cross-family critic = `codex-analyzer` (or `gemini-analyzer`); the Claude `ingest-critic` is the same-family pass. Moderate.
- **Mode 2 — Codex Desktop (`spawn_agent`) — the recommended Codex path:** spawn the 5 roles **as named role agents reading their artifacts from `_proposals/<run-id>/` (§8 persistence)** — do **NOT** use `fork_context` to carry history into a role, because `fork_context` cannot also set `agent_type`, so you lose the named-adapter hard boundary. Cross-family critic = **`gemini-analyzer`** (default — token-optimal), fall back to `claude-analyzer` if `agy` can't start; the Codex `ingest-critic` is the same-family pass. **Read-only reality:** `spawn_agent` has no sandbox read-only mode — it gates by interactive per-action approval, which spams prompts across read-only roles. The practical workaround is to run Codex in **YOLO for the ingest run** so (a) Stage A subagents stop prompting and (b) `agy` can bind its localhost port. **Tradeoff that must hold:** under YOLO, Stage A read-only-ness is enforced only by agent instructions + the per-page human gate, not a sandbox — the Curator stays in the loop; never auto-write or blanket-approve. Want true sandbox read-only? Use Mode 3.
- **Mode 3 — Codex CLI (`codex exec`) — no subagents:** stitch the pipeline by hand in one session — run the five roles as sequential prompted phases producing the **Q/R/C/D artifacts only** (in-session self-critique never counts as a verdict). Then two independent external critic passes: (a) fresh `codex exec --ephemeral --sandbox read-only` → Codex verdict; (b) cross-family analyzer (`gemini-analyzer`, else `claude-analyzer`). The moderator receives only these two + the shared artifacts. True sandbox read-only, most manual; prefer Mode 2 for ergonomics.

**Gemini caveat:** `agy` must bind a localhost language-server port — works when the executor allows the bind (Codex YOLO, or outside the restrictive sandbox); hangs under Codex's default sandbox (`bind: operation not permitted`). If it cannot start, fall back to `claude-analyzer` — **do not wait on it** (a hung analyzer is not a verdict). A Gemini verdict counts only when the run actually returned. If a cross-family pass stalls, walk the gemini-analyzer **stuck-recovery router** (STDIN / trim to the review surface / chunk / kill-guards — R18). Only when the router is **genuinely exhausted**: `supervised` → the proposal **stays in Stage A** for the human; `autonomous` → the run **auto-downgrades `deep`→`medium`** (`depth: medium`, log `downgraded_from: deep` — §12.1 / R18 #6). **Never pass on a single verdict.**

### Review mode (`supervised` | `autonomous`) — the Stage B gate axis (R15/R19)

**Orthogonal to Mode 1/2/3** (which is *runtime capability*); this is *who gates the write*. Chosen once per run at kickoff; default = the resolved `review_mode.default`.

- **`supervised`** — the per-item human Stage B (default; everything below is unchanged).
- **`autonomous`** (interactive review-off — the user present, switched on; **not** scheduling/cron, which stays manual-only). The tier's **critic gate** is the gatekeeper (§2): pass + clean route → **auto-write per the recommendation**; contested → **auto-defer** to `_governance/` (`kind: redistill` for single-page quality); a run-end **close-out report** lists written / deferred[page · reason · kind]/ tier / weak-gate(`medium`) flag. The `.write-auth.json` (event `distill-stageb`) is generated after the critic gate passes (F-A1b). **Guardrails:**
  - **B1 (fail-closed):** any critic reject or cross-family DISAGREE → do **not** write; auto-defer. Never write on a single-family pass; never let the orchestrator pick a winner.
  - **B2 (auto-fix-and-continue — replaces R12's passive defer):** a `pre_existing`-blocked existing page is **auto-fixed in place** *only* when the fix is **mechanical / compliance-only** (e.g. §5.15 prose-voice, a dead frontmatter field) → re-read it + re-run Comparator→Distiller→critic(s) (**consumes one §9.2 cap-2 round**, F-A4) → continue. Four-way classification holds: **compliance** (skip) · **mechanical-fixable** (auto-fix now) · **needs-redistill** (→ backlog `kind: redistill`) · **park** (defer). Hitting the **same** `pre_existing` after a fix → **reject, no loop** (Part 1.5 F7).
  - **B3 (content-moving governance):** still **floors at `deep`** (§12.3); executed per the Curator's kickoff choice + an annotation; the close-out report **explicitly lists every deletion / merge**; §11.7 dead-link verify failing → **auto-rollback** (no new field needed).
  - **Cap-2 counting (F-A4):** the **pre-scan** (B2's sweep *before* Stage A round 1) is **round 0 — free, does not consume cap-2**; cap-2 counts from Stage A round 1. Pre-scan runs in **both** modes (supervised → report to the human; autonomous → B2 auto-fix), scoped to the **Comparator's target / neighbor pages** (the pages this run will touch).
  - **No inline block (F-A10):** autonomous never stops to ask; every blocking maps to auto-resolve (router / B2 / repair / conservative default) or auto-defer.

### Stage A sequence (read-only → proposal)

Spawn each role in order; pass exactly the §8 fields/IDs; after each role, confirm the output carries the §8 keys (a missing field is a stop, not a guess). **Persist each role's output as a file** under `_proposals/<run-id>/` + maintain `STATUS.md` (§8 persistence rule — multi-agent runs must persist; downstream roles and round-2 reruns get **paths, not pasted content**). Fast single-pass stays in-conversation. (Governance debate persists into the `_governance/` candidate file instead — §11.6.)

1. **Question** — spawn `ingest-question` with `source_path`. → `question.out` (`Q0/QB1..8/QS*`, `differentiation_candidates`, `sufficiency_verdict`).
2. **Reader** — spawn `ingest-reader` with `source_path` + `question.out`. → `reader.out` (anchored `R*` claims w/ importance, argument edges, `coverage`, `answerability`, `question_passthrough`).
3. **Comparator** — spawn `ingest-comparator` with `reader.out`. → `comparator.out` (`relationship_verdict[C*]`, `differentiation_status`, contradictions, `most_likely_wrong`).
4. **Distiller** — spawn `ingest-distiller` with all prior outputs. → `distiller.out` (per-`C*` routes, `D*` drafts/deltas, `omitted_or_refused`, conflicts, `sufficiency`). If `INSUFFICIENT-FOR-DRAFT`, route back — do not force a draft.
   - **Packet completeness self-check (before dispatching the Critic):** all role artifacts exist on disk; Reader is claim-level `R*`+`loc` (not a source-level summary); every `update_delta` carries a non-empty `preimage`; `body_ops`/`new_drafts` are the **literal prose to write** — not an R-ID summary or a description of the edit (e.g. "add R3+R5 about X" is a *summary*, not prose; this is a known drift mode, §8) ; `body_ops` contain **no imperative placeholders** (banned patterns: "fill in with…", "fill in with…", "TODO", "fill in the specific…", "<…>"-style stubs) — any hit → `INSUFFICIENT-FOR-DRAFT`, route back, do not send a half-baked packet to the Critic. *(Honest positioning (R14): for the orchestrator's own compliance drift — B-class — this prose-level self-check is weak insurance; the durable lever is the scriptable packet-linter — run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/ingest/scripts/packet_linter.py <packet>` (WS6; any HARD hit → INSUFFICIENT-FOR-DRAFT). The standing backstop is the Critic catching a summary-as-prose under §5.4 and the human catching bare codenames under the R4 expansion gate below.)*
5. **Critic stage** — **tier-conditional (R26):** **`deep`** = 5a + 5b + 5c (two families + moderator); **`medium`** = **5a only** (one same-family pass — no cross-family, no moderator); **`fast`** = **skip the critic stage entirely**. Slots per Execution modes:
   - 5a. **Same-family critic** — spawn `ingest-critic` with the drafts + all prior outputs. → `critic.out` = `<family>_critic_verdict(pass|reject)` + findings tagged `§5.n`/gate `@loc` + hard-gate results.
   - 5b. **Cross-family critic** — different-family analyzer (read-only) on the same drafts, focus = §5 reject conditions, **same output schema as 5a** so the moderator aligns finding-by-finding. **Dispatch MUST state:** "You are reviewing a **Stage A proposal**; the vault is **intentionally unwritten** (§2 iron rule) — judge the proposed artifacts as text. Absent target files and unchanged frontmatter are the EXPECTED state, not defects; do not treat them as dead links or missing pages."
   - 5c. **Moderator** (you): reconcile → `MODERATOR_RECONCILE` `{preference, supported_side, reason, verdict}`. Both pass → proceed. Both reject → route back. Disagree → surface both to the Curator (the human is the final judge). The two critics never call each other.

### Rounds (cap 2)

On reject, the **Distiller writes a repair spec** first — per blocking finding, the exact offending snippet → its replacement text (the Critic only *found* the problem; authoring the fix is the Distiller's job). **Class-level findings get a whole-section rewrite, not per-line scraping** (scraping leaves the defective sentence skeleton; regenerate the prose from the R-IDs). **§5.15 prose-voice is always class-level** — when it fires, sweep *every* section of the page (Limitations, Open-questions, cross-refs, …) for the same pattern in one pass, never one sibling sentence per round (the Critic tags it `class: §5.15`). Then route each finding to its owner role and re-run it **plus its downstream dependents** (invalidation DAG): Question rerun → Reader+Comparator+Distiller; Reader rerun → Comparator+Distiller; Comparator rerun → Distiller; Distiller rerun → Distiller only. Then **the tier's critic stage re-runs** (`deep`: both families + `MODERATOR_RECONCILE`; `medium`: the one same-family pass; never a single combined pass that merges families — §9.5 / R26). IDs append-only / `supersedes`; round counter lives in `STATUS.md` (§8 validator forbids silent reset). Early stop at zero blocking findings.

**Cap = 2 rounds, and every action that re-enters the Critic consumes it** — a repair re-pass AND a curator-manual-triggered re-run (R12) both count. Cap exhausted while still blocking → **reject-to-Curator with residuals; never a third round.** (The autonomous **pre-scan** that runs *before* Stage A round 1 is **round 0 — free, not counted**; cap-2 starts at Stage A round 1 — F-A4, see Review mode.) The count is **tier-agnostic** (R26): for `medium`, round 1 = the initial same-family pass, round 2 = the repair re-pass — same cap as `deep`, each pass single-family.

**Subset proposal (Curator-level remedy; shared with the R12 deadlock exit).** When a packet is part-clean — some items pass the tier's critic gate, some don't (a cross-family split at `deep`, a same-family reject at `medium`, or a `pre_existing` blocker) — the Curator may approve a **subset**: the passed items are split into their own §6-shaped packet, **re-run through the tier's critic stage** (deep: both families; medium: the one same-family) (cheap on a smaller packet; you cannot reuse the old verdict — removing items can orphan a reference), then written via Stage B. The contested/blocked items do **not** ride along. **Salami red-line:** a contested item reaches Stage B only via a future packet that itself fully passes the gate — never by slicing it into ever-smaller subsets to dodge the gate. The run dir is **not** deleted on a subset write-back (§9 lifecycle: only a terminal run deletes).

### Deadlock exit — pre-existing-page blockers (R12)

Every Critic blocking finding is tagged `finding_origin` (§8): **`introduced_by_delta`** (this draft wrote it) · **`pre_existing`** (the target page was already non-compliant — e.g. §5.15 prose-voice in an early-ingest page that Stage A cannot edit) · **`mixed`** · **`n/a`** (finding on a NEW-page draft — no pre-existing target). Routing:
- **`introduced_by_delta`** → normal repair (Distiller writes the repair spec, above).
- **`pre_existing`** → the run cannot fix it (Stage A is read-only on existing pages); don't loop the pipeline. Present the Curator a **three-way deadlock exit**:
  1. **Clean subset + backlog** — write the items *not* blocked by the pre_existing page (subset proposal); file the blocker (page, §5.n, offending snippet, `finding_origin`) as a **`kind: redistill`** candidate in `_governance/` + snapshot to `log.md`; the page is fixed later by its own re-distill (single-page quality — spec §11.1, R27).
  2. **curator-manual now** — Curator authorizes a `curator-manual` edit (§3) to fix the existing page immediately → mandatory re-read + Comparator→Distiller→both-critics re-run (consumes a cap-2 round; same-finding recurrence → reject, no loop).
  3. **Defer the whole run.**
  - **In `autonomous` mode (R19 B2) there is no three-way human choice** — the orchestrator auto-routes: **mechanical / compliance-only** fix → apply in place + re-read + re-run Comparator→Distiller→critic(s) (one §9.2 cap-2 round, F-A4) + continue; **not mechanically fixable** → auto-defer to backlog `kind: redistill`; the close-out report lists it. The **same** `pre_existing` recurring after a fix → reject, no loop (Part 1.5 F7).
- **`mixed`** → split: the `introduced_by_delta` part repairs; the `pre_existing` part takes one of the above.

**Reject-to-Curator report format** (orchestrator duty, R4-aligned): present each blocking finding as **plain-language why + verbatim offending snippet + `finding_origin` + recommended action** (`repair | re-distill-backlog | curator-manual | split-subset | defer`) — never a bare `§5.n` ID the human must decode.

### Assemble the §6 proposal

One proposal: candidate `source` page; `concept`/`entity` deltas; proposed NEW pages (full drafts); synthesis candidates; conflicts + options; confidence + open questions; critic reject/fix history; and the three verdicts (5a + 5b + `MODERATOR_RECONCILE`).

Before Stage B, always assemble a **Curator review packet** from the proposal. It must list, for every source note or proposed write path: `note/source name`, `proposed action` (`create | update | delete | defer | governance filing | ignore`), `reason`, `exact md file(s) to modify`, `section/heading or frontmatter field`, `proposed content/delta summary`, and `gate/status`. If the item is deferred to `/lint` or `_governance/`, say so explicitly instead of leaving it implicit. Stage B's approval matrix is derived from this packet.

**Human-facing expansion (R4):** anything you put in front of the Curator — packet rows, approval prompts, conflict surfacings, deadlock-exit choices — must **expand every internal ID to a human-decodable form**: page title + file path + the verbatim claim/snippet it refers to. A bare `R12`/`C3`/`D2`/`G-…` the Curator cannot decode is not an acceptable question. (Internal AI-to-AI §8 handoffs keep bare IDs — this rule is human-facing only.) **Emit gate (R14):** before presenting any human-facing block, scan it for an unexpanded `R*`/`C*`/`D*`/`G-*` token — a hit means the block is not ready, expand it first. (This is the orchestrator-side analogue of the packet-completeness self-check.)

### Stage B — human approval + write-back (§9 contract)

- **Gate (§9 duty 5, noted as §9.5):** no Stage B without both family verdicts + `MODERATOR_RECONCILE`.
- **Approval matrix — per item** (§2.4): derived from the Curator review packet; the `source` page; every `update_delta[target]`; every NEW page; every conflict resolution. Unapproved items are not written.
- **Transaction** (full spec: §9 Stage B write-back contract): (1) preflight — re-confirm vault-root gate, validate read-state stamps, verify NEW slugs don't exist, **confirm the A0 kickoff record (`kickoff: {tier, review_mode, source}` in STATUS.md, or the §12.6 triage record for fast) is present — absent, or `source: headless` on an interactive run → ABORT, do not write**, capture `index.md`/`log.md` preimage, **then generate the write-authorization artifact (spec §3, `event: distill-stageb`, complete target manifest)**; (2) write approved pages/deltas to the `wiki/instructions.md` templates — every delta appends `[[wiki/sources/<this>]]` to the target's `sources` and bumps `updated`; set `depth` to the run's tier (`deep` / `medium` / `shallow` for fast); (3) refresh `index.md`, append `log.md` (approvals + verdicts); (4) flip `ingested:` **last**, only if it was `false` (re-distill leaves it untouched); **delete the artifact as the final act**. Any failure → roll back from preimage (and still delete the artifact); no partial commit.
- Persist nothing to `wiki/` before approval. Multi-agent runs persist role artifacts under `_proposals/<run-id>/` (+ STATUS.md); only fast single-pass stays in-conversation; governance debate artifacts live in the `_governance/` candidate file (§11.6). The run dir is deleted only when the run is **terminal** (§9 lifecycle), not after a partial/subset write-back; audit always survives in `log.md`.


## Internal orchestration — batch / maintenance

## Internal orchestration — batch / maintenance (R21: no longer a typed command)

**`/ingest flow` is retired as a command (R21 — flow dissolved into the internal pipeline).** The batch / campaign / maintenance orchestration below is **internal machinery** the user-facing commands route through: `/ingest [path]` (single) or `/ingest` with **batch** scope picked at the kickoff questionnaire runs the extraction loop; `/lint` runs the health + governance loop. The user never types `flow` — they choose scope at kickoff. It only sequences and gates; it never writes `wiki/` itself — every write goes through the owning contract. Manual-only (the Curator invokes it; no self-scheduling until the manual-only decision is formally revisited, §6).

### Kickoff questionnaire (R25) — every run before Stage A, surfaced as an actual question; every answer has an overridable default

| Question | Options | Default |
|---|---|---|
| **Scope** | single source · batch (→ pick a topic, then cluster + waves) | single |
| **Tier** | fast · medium · deep | `tiers.default` (from .vault-meta) |
| **Cross-family model** (deep only) | from `critic.gate.cross_families` | auto-router (R18) |
| **Review mode** | supervised · autonomous | `review_mode.default` (from .vault-meta) |
| **Progress display** | — | always on |

**Conflict precedence:** explicit flag (`--tier`, `--review`) **>** questionnaire answer **>** the resolved config default (`tiers.default` / `review_mode.default`, from `.vault-meta`). A batch run additionally asks the cluster/wave split (R24 — AI proposes, Curator confirms at P2).

**Every-run gate (A0 — mechanical).** This questionnaire is the detail behind the SKILL **Preflight kickoff-confirmation gate** (Preflight step 4): it applies to **every** `/ingest` run — a single `/ingest [path]` too, not only batch. **Surfacing the defaults is not asking.** The confirmation is **recorded**: persisted runs write `kickoff: { tier, review_mode, source: flag|question|headless }` into `_proposals/<run-id>/STATUS.md` (fast → the §12.6 triage record); **Stage B preflight (§9) confirms that record before generating the write-auth — absent, or `source: headless` on an interactive run → abort.** `source: headless` is allowed **only** with explicit `--headless`/CI-cron evidence (logged `headless_evidence`); an interactive runtime (incl. a human-launched `codex exec`) is barred from it; ambiguous → fail-closed (ask). Claude `/ingest` and Codex `$ingest` read this same gate (shared SKILL).

**Backlog view (A6.5):** a `/ingest` with **no path** opens the **backlog picker** — candidates listed by `ingested: false` (fresh) and `depth: shallow | (missing)` (re-distill targets) — so the human picks from the actual work queue instead of naming a path.

### Progress substrate (R25/R28) — STATUS as the ledger + a per-gate human line

- **Run-level** `_proposals/<run-id>/STATUS.md` (§8) tracks one run.
- **Campaign-level** STATUS ledger is a **separate, additional file** (F-A8 — coexists with the run-level one, never replaces it; §8 documents both scopes): minimal fields = `campaign-id`, each wave's state, current phase, the next human gate, done/pending counts, and a pointer to `_campaigns/<id>/binding-verdicts.md`.
- At every gate, emit a **human-facing line** (R4-expanded): "You are in Phase X | completed Y | you need to decide Z". (Terminal text now; UI later.)

### Autonomous close-out report (R28) — at the end of every `review_mode: autonomous` run

Full and R4-expanded (each page = title + path + verbatim where it matters — §9 report format):
- **Written:** each page (title · path) · the tier used · a `medium` weak-gate flag if any.
- **Deferred:** each item (page · reason · `kind: structural | redistill`).
- **Structural findings** the Comparator surfaced → **auto-filed** as `_governance/` candidates, but only after validating `id / kind / pages / provenance / filed / status` are complete (+ `type` for `kind: structural`; redistill omits it — **else report, don't file** — §11.2); then **prompt after the run** whether to continue into them.
- **New topic** with no `context/wiki-purpose.md` block → **prompt after the run** to draft one (never blocks; pipeline proposes only — F-A6, R20).
- **Charter-relevant concept CRUD (A7 — purpose.md trigger, propose-only):** the agent that created / deleted / heavily-changed a concept this run **self-assesses charter relevance** and, if relevant, **prompts a `wiki-purpose.md` delta draft after the run**. **Charter-relevant** = a new concept that *expands the topic's Scope*, a deleted/merged concept that was a *Thesis load-bearer*, or a *scope-boundary shift*; a routine concept delta does **not** trigger (threshold — otherwise it fires every run). Like every purpose touch this is **propose-only even in autonomous mode** — the human applies it (F-A6: the wiki may not rewrite its own charter). This is finer-grained than the topic-level prompt above (which only fires on a brand-new topic), and is backstopped by the lint timestamp check (A7, lint §15).

### Close-out housekeeping (A5 — every run, both modes; auto + reported)

After Stage B, the orchestrator runs a **close-out self-check** deciding whether the run's transient work-state can be swept. Cleanup is **housekeeping, not a guarded write** — `_proposals/` and `_governance/` are §3 "unguarded by design" work-state and the audit always survives in `log.md` + git, so deletion needs no `.write-auth.json` and runs in **both** supervised and autonomous modes (reported either way). The human's only remaining question is "is this run actually done?" — and the self-check answers it mechanically:

- **Item state machine:** every run item is `pending` → one of `written` | `rejected` | `deferred-snapshotted` (finding-classification + evidence + offending snippet snapshotted to the re-distill backlog + `log.md`). **Terminal = zero `pending`** (every item ∈ {written, rejected, deferred-snapshotted}). State source = `STATUS.md` artifacts/gate_state.
- **On terminal →** delete this run's `_proposals/<run-id>/` (+ its `STATUS.md`), delete the spent `.write-auth.json`, and delete any `_governance/G-*.md` this run **resolved** — **re-confirming each file's *current* `status` is still `resolved`/`dismissed`** (not re-opened or superseded by later info) immediately before deleting; a re-opened candidate is kept. Report what was swept.
- **On partial** (any `pending`, or a subset/deadlock deferral still carrying live `STATUS.md` round/supersedes state) → **keep everything, note why.** Never sweep a mid-flight run (it would lose deferred items' state — §9 lifecycle).
- **Campaign (`_campaigns/<id>/`):** terminal = **P5 closure** passed (index integrity + dead-link + log audit). On closure, **archive** (move to `_campaigns/_archive/<id>/`, or set `archived: true`) — **never delete**: the binding-verdicts must survive for traceability. Archiving is the P5 step (Curator-confirmed, or the autonomous close-out).

### Metadata policy (A6 — auto-apply vs propose, by use-threshold)

Principle: **apply what is mechanically safe; propose what changes a standard** — pushing human decisions to the genuinely necessary.

- **Tags.** An existing tag (already in `wiki/tags.md`) → **auto-apply** to the page at Stage B. A **new** tag → auto-apply to the page (live) **+ voidable + listed in close-out**, but **not** written into `wiki/tags.md` (that is a taxonomy mutation — lint proposes it, lint §8). Every tier (incl. `fast`) emits a **tag suggestion + one-line reason** in the Distiller output and the §6 Curator packet.
- **Topics (propose-only).** An existing canonical topic → auto-apply. A topic **used 5+ times but not yet canonical** (an example case) → **auto-draft** the addition to the canonical list (`wiki/instructions.md` Active topics + a `wiki-purpose.md` block) + report; the **human applies** it — never auto-write the charter (F-A6, same rule as A7). A **brand-new** topic → route the page to the nearest existing topic + file a new-topic candidate + **prompt after the run** (R28).
- **Multi-topic routing (A6.2).** The primary topic is decided by the `wiki-purpose.md` Scope charter; cross-topic membership rides on wikilinks + tags, not a second `topic:`. Charter decides → autonomous auto-picks; charter genuinely ambiguous (e.g. an item spanning two adjacent topics) → human decides. Either way record a **primary-topic decision record** (source frontmatter `topic_decision:` or the close-out): `candidate_topics[]`, `chosen + reason` (cite the charter line), `excluded[]`, `cross_topic_links/tags` (the compensating wikilinks/tags).
- **Command chain (A6.4)** = the existing steady-state double loop: `tidy` (frontmatter) → `/ingest` (content) → `/lint` (mechanical + governance) → re-distill. Already wired; no new command.

### Bootstrap (R20)

On `flow init`, draft a first `context/wiki-purpose.md` from the existing `wiki/index.md` (one block per topic) for the Curator to edit — **propose only, never auto-apply** (F-A6).

**Steady state (the primary form) — two independent loops, coupled only by the queue:**

```
Loop 1 (extraction): note arrives -> tier pick (fast | medium | deep) -> /ingest run -> its own Stage B
                       | Comparator files out-of-scope structural findings (§11.2)
                       v
Loop 2 (governance): _governance/ queue  <- weekly /lint semantic scan  <- Curator filings
                       -> /lint governance: triage (AI proposes, Curator batch-confirms) -> fast | medium | deep -> write-back -> verify
```

Extraction writes are never held hostage to open governance candidates.

**Campaign (cluster rebuild — a scope parameter on the same loops).** Scope by topic/tags per the topic grouping plan (one cluster per topic group):

| Phase | What | Human gate |
|---|---|---|
| P0 Intake | inventory sources + existing pages + bridges; `/tidy` check on new raw | review inventory |
| P1 Baseline | scoped `/lint` (mechanical + governance candidates) | confirm triage |
| P2 Ontology gate | source-first clean-room proposal: per-page verdicts **+ per-note tier plan (§12)**; on approval, write both to **`_campaigns/<id>/binding-verdicts.md`** (§12.5) | **Curator approves → the file becomes the §11.3 binding contract for the whole campaign** |
| P3 Ingest loop | per-source runs, **each loading the P2 file via Read-first**; contradicting routes → `verdict_drift`, tier deviations → `tier_drift` — filed, never applied; mid-run upgrades free per §12.1 ratchet | Stage B per run |
| P4 Governance pass | resolve the accumulated queue (triage → fast/medium/deep → write-back) | triage + per-item |
| P5 Closure | index integrity, full dead-link scan, hard-gate spot check, log audit, git milestone commit | final review |

Why P2/P3 are shaped this way: without verdict loading, per-run approvals can silently contradict the approved ontology, and the cleanup costs a full governance pass. Loading verdicts and filing instead of acting is the structural fix.

**Cluster / wave structure (R24 — three layers: topic → cluster → wave, no fourth).** The AI **proposes** the split at **P2**; the Curator confirms. **Wave grouping criterion:** topic affinity (same topic/tag) **+** source overlap (shared `sources[]` / wikilink) — strongly-related notes ingest in the same wave (one read serves several, less re-reading) — with a **per-wave size cap**. Each extraction run additionally pulls its **related wiki pages into scope** = the B2 pre-scan (R19); scope is **only the pages the run will touch** (the Comparator's targets / neighbors), resolving "pull related pages" vs "scan only what changes".

