# Tier & contestability triage — extracted from distillation-pipeline.md (WS3 split)

> Section number §12 preserved as stable anchor; cross-references (§N.M) unchanged — locate files via the Section Map in distillation-pipeline.md.

## 12. Tier & contestability triage (the routing contract)

Every run — extraction or governance — starts with an explicit, auditable tier decision. Routing must never live in the executor's head: objectify the decision, bind it, and make deviation a filed event. **Scope is judged against `context/wiki-purpose.md`** (the topic's intent block — Goal / Key Questions / Scope in·out / Thesis, R20): material outside the topic's declared *Scope — out* routes to `source-only` / `defer` / another topic rather than spawning a new page. (A scope signal, not a tier signal; the run reads purpose but never writes it — F-A6.)

### 12.1 Operational rule

**The user-selected tier is a hard cost CEILING (default = the resolved `tiers.default`).** Within the ceiling, triage runs the **cheapest tier it can prove safe** — "not contested" is not enough; absence of proof routes UP to the ceiling, never above it. The burden of evidence is always on going cheaper, never on staying at the ceiling. A run **never auto-exceeds its ceiling**: a hard trigger (§12.4) that would need a tier *above* the ceiling is satisfied **up to the ceiling**, then files a gap candidate (§11.2) and flags it in the close-out — it does not silently blow the budget. **Exception — mandatory-floor routes (§12.3/§11.5, e.g. `merge` = deep):** a floor route cannot run *below* its floor (you cannot half-merge), so when its floor exceeds the ceiling it **defers** (files the candidate), it does **not** "complete at the ceiling" — completing-at-ceiling is only for extraction *depth*, where a shallower page is still valid. (At the default `deep` ceiling this is behaviourally identical to "deep is the default"; the ceiling only bites when the user caps lower.) **(Unified vocabulary, both run types: `fast` < `medium` < `deep`; governance's pre-unification `speedy`/`debate` = `fast`/`deep`.)**

- **Re-extraction (the only over-ceiling path):** lifting a page to a higher tier is a fresh run at a higher ceiling, never an automatic in-run jump. `depth: shallow|missing` marks a re-extraction candidate; an **explicit** user request to re-extract a named path **overrides the `ingested:` skip** (explicit request wins). Re-extraction only deepens (never downgrades), is bound by its own ceiling, and a failed re-extraction terminates without looping (F-A9).

- **One-way ratchet, ceiling-bounded:** upgrading (`fast → medium → deep`) is automatic and approval-free the moment any hard trigger fires mid-run — **but only up to the ceiling.** A trigger that would need a tier *above* the ceiling does **not** auto-upgrade: the run completes at the ceiling, files a gap candidate (§11.2), and flags it in the close-out; lifting the ceiling is a new re-extraction run (above), never an automatic in-run jump. Downgrading mid-run is forbidden — it becomes a `tier_drift` candidate (§11.1) and the run stops to ask (the "cheapest provable tier" is chosen once at triage, not lowered mid-run). **Sole auto-downgrade exception** (the resolved `tiers.autonomous_deep` policy): an **autonomous** run whose chosen `deep` tier is impossible because *every* cross-family analyzer is unreachable auto-downgrades to `medium` per `all_cross_family_unavailable`, logged `downgraded_from: deep` + reason (R18 #6 router fallback, F-A3) — a content disagreement never triggers this (`content_disagree` defers, §7). This is the only sanctioned downgrade.
- **Voidability (the PROD principle):** a `fast` or `medium` outcome is never final. Any later load-bearing objection — a lint finding, a critic finding, or the Curator — automatically reopens it. The cheaper tier buys speed, not finality.
- **No-consensus is a legitimate outcome:** when a debate ends without sufficient grounds, `defer` / keep-status-quo with a named `reopen_condition` is the correct verdict. Do not force a tidy ruling.

### 12.2 Extraction admission — fast requires ALL five predicates (any failure → the next tier up to the ceiling)

> **Medium is selectable two ways:** explicitly at kickoff (R25), **or** as a triage downgrade target within the ceiling when the **medium-test** passes — F1–F4 are not all met (so not `fast`) **but** all three hold: (a) no signal that a new concept/synthesis page is warranted, (b) no cross-page contradiction, (c) differentiation is judgeable by a single same-family critic (no heavy-overlap needing a cross-family pass). All three → `medium`; any one missing → the ceiling tier. A `medium` extraction runs this **same 5-role pipeline** with **one same-family critic** (no cross-family, no moderator) and writes `depth: medium` (R26). (The medium-test is a *triage-time* selection within the ceiling, not a mid-run downgrade — §12.1.) A fast-fail whose medium-test also fails escalates to the ceiling (default `deep`, §12.1).

| # | Predicate | How it is checked |
|---|---|---|
| F1 | **Structure (mechanical):** source type is whitelisted (announcement / tool list / link card / single-point short post) AND body ≤ ~800 words AND single-topic. Transcripts, essays, and multi-claim arguments are **never fast regardless of length**. | word count + type check at triage |
| F2 | **Routing (an escalation gate, not an output constraint):** fast uses the same §6 proposal envelope, but `Proposed NEW pages` must be empty, no new tag/topic, and deltas touch ≤2 existing pages. If analysis discovers a warranted NEW page / tag / topic mid-run → **abort fast, escalate to deep** (the trigger fires; the run does not "just not propose"). | inspect the proposal envelope |
| F3 | **Comparison:** fast still runs a mini-comparator (read `index.md`, name neighbors) — fast is compressed analysis, never skipped analysis. Placement must be unambiguous; ≥2 plausible target pages → deep. | neighbor list in the triage record |
| F4 | **Conflict:** zero contradiction signals against existing pages. | any contradiction → deep |
| F5 | **Evidence duty:** `why_not_deep` cites evidence for F1–F4 item by item (not assertions), so the Curator can verify at a glance. | triage record |

### 12.3 Governance admission — fast is a route whitelist (any content movement → deep)

Fast (the renamed `speedy`) may only carry dispositions that **move no content between pages**:
- `keep`, `defer`, `dismiss`
- `delete` only when real inbound links = 0 (mechanically counted; index/log historical mentions excluded)
- `rename` only when inbound ≤ 2 AND the change is purely the title/slug (no content edit)

`merge`, `source-only`, `split` — and any rename that touches content — **always floor at `deep`** (never `fast` or `medium`): moving content is an argument-structure-preservation problem and requires the cross-family adversarial check (R19 B3). (example: G-03 source-only correctly went through the deep debate; G-01 pure deletion was correctly fast.)

### 12.4 Hard escalation triggers (all from existing §8 fields — no new detectors)

Any of these fires → automatic upgrade **up to the ceiling** (a need above the ceiling completes at the ceiling + files a gap candidate per §12.1, never auto-exceeding; a route's mandatory floor per §11.5/§12.3 — e.g. merge = deep — that exceeds the ceiling → defer, never run below the floor): `sufficiency` insufficient / `INSUFFICIENT-FOR-DRAFT`; important-claim `contradictions`; a synthesis candidate appears; `differentiation_status` unresolved or heavy overlap with an existing page; load-bearing items in `omitted_or_refused`; a route conflicting with a binding verdict (§11.3 / §12.5); for governance — multiple plausible merge survivors, canonical conflict, or a large inbound-link blast radius.

### 12.5 Binding tier plan (campaign) — `_campaigns/<campaign-id>/binding-verdicts.md`

- **Location & nature:** campaign state lives under `_campaigns/<campaign-id>/` — **not** `_governance/` (that folder is the candidate queue: one candidate per file, deleted on resolution, §11.1; campaign state is a different species: it lives until P5 closure and is then archived, with the audit in `log.md`).
- **Content:** the Curator-approved ontology verdicts AND the per-note tier plan, written at flow P2 approval.
- **Wave structure (R24):** a campaign scopes by **topic → cluster → wave** (three layers, no fourth). The AI **proposes** the cluster/wave split, the Curator confirms at P2; wave grouping = topic affinity + source overlap, capped per wave (mechanics in the SKILL internal-orchestration section).
- **Loading (first implementation, effective immediately):** every run's Read-first step MUST check for an active `_campaigns/*/binding-verdicts.md` and load it. File absent = no active campaign = skip silently (not an error). The SessionStart hook (when installed) is enforcement redundancy, not the primary mechanism.
- **Deviation:** a route or tier contradicting the plan is never applied — it becomes a `verdict_drift` / `tier_drift` candidate.

### 12.6 Triage record (objectified, every run)

Required output before the run proceeds: `recommended_route`, `alternative_routes[]` (mandatory — proof that other routes were considered), `hard_triggers[]`, `why_not_lower_tier` (or `why_not_deep`), `reopen_condition`. The run's `log.md` entry records the tier + the one-line why. (These records accumulate into the future lint advisory: "rate of fast-tier pages later re-distilled" = post-hoc triage accuracy.)

---

