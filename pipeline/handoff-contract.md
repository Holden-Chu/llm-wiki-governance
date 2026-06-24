# Handoff contract (stable IDs + fields) — extracted from distillation-pipeline.md (WS3 split)

> Section number §8 preserved as stable anchor; cross-references (§N.M) unchanged — locate files via the Section Map in distillation-pipeline.md.

## 8. Handoff contract (stable IDs + fields)

Every role reads/writes a **named artifact** with stable IDs and exact field names, so nothing is lost between roles and the Critic/orchestrator can verify.

**Persistence (multi-agent runs MUST persist; was "may"):** any multi-agent run (deep extraction, governance debate) writes each role's artifact as a **file** under one run directory `_proposals/<run-id>/` (`run-id = <YYYY-MM-DD>-<slug>`), alongside a `STATUS.md` index and the assembled `proposal.md` (§6). Downstream roles and round-2 re-runs receive **file paths, not pasted content** (this is what replaces a runtime's missing "recall the same agent" primitive — a fresh agent reading its own prior artifact ≡ memory recovery). Only the **fast single-pass** tier (no subagents, no rounds) may stay in-conversation. **Governance-mode exception (§11.6):** debate role artifacts are persisted **into the `_governance/G-*.md` candidate file** (its `## Debate artifacts`), the cross-session source of truth; a governance run's `_proposals/<run-id>/` is at most a working mirror, never the authority.

`STATUS.md` (the run index; the ONLY index file — never a `README`) carries: `run_type: single | campaign | scheduled`, `current_round`, `gate_state`, an artifacts table (`file → role → round → current | superseded-by-X`), `blockers`, `next_action`. The orchestrator **validates it at preflight** (§9): round number monotonic non-decreasing, supersedes chain intact, every consumer reads only `current` artifacts — abort on violation. This validation is what makes round-count tampering visible (enforcement, not mere discipline).

**Two STATUS scopes (F-A8, R25).** The above is the **run-level** index (`_proposals/<run-id>/STATUS.md`). A **campaign** additionally maintains a **separate campaign-level ledger** — a distinct file that **coexists with** (never replaces) the per-run ones — with minimal fields: `campaign-id`, each wave's state, the current phase, the next human gate, done/pending counts, and a pointer to `_campaigns/<id>/binding-verdicts.md`. It is the substrate for the flow's progress display (terminal text now, UI later).

**Stable IDs**
- Question: root `Q0`; baseline `QB1..QB8`; staged `QS-<orient|chal|synth>-n`.
- Reader: claims `R1..Rn` — **append-only across the 2 rounds** (never renumber).
- Comparator: claim-clusters `C1..Cn`.
- Distiller: draft blocks line-numbered or `D1..Dn`.

**Producer → consumers** (each consumer's `<role>` receive-block names these exact keys):

| Artifact | → Consumers | Required fields |
|---|---|---|
| `question.out` | reader, distiller, critic | `root_question(Q0)`, `baseline[QB1..8]`, `staged[QS*]`, `gaps_conflicts_dims`, `differentiation_candidates[[..]]`, `sufficiency_verdict` |
| `reader.out` | comparator, distiller, critic | `claims[R*: type, evidential_distance, importance(load_bearing\|foregrounded\|supporting\|incidental), loc, verbatim, restated]`, `argument(edges by R#)`, `inferred[]`, `coverage[Q-id → covered(R#)|partial|uncovered + why]`, `answerability`, `budget(found/reported)`, `secondary_summary`, `question_passthrough` |
| `comparator.out` | distiller, critic | `neighbors[+why]` (may be `[]`), `excluded[+why]`, `retrieval_exhausted(bool)`, `relationship_map[neighbor → buckets, anchored both ends]`, `relationship_verdict[C* → {candidate_rids, relationship, target_page, target_type, contradictions[]}]`, `differentiation_status(required-for-concept-synthesis\|n/a-for-source-only)`, `most_likely_wrong` |
| `distiller.out` | critic, **orchestrator** | `routes[C* → route + driven_by]`, `new_drafts[D*/line-numbered — literal page prose]`, `update_deltas[target, preimage(MANDATORY — the target's existing line-span(s) the delta touches, verbatim; empty preimage → INSUFFICIENT), body_ops(the literal replacement prose to write — never an R-ID summary or a description of what to write), frontmatter_ops, preserved, R#]`, `omitted_or_refused[R# + reason]`, `synthesis_candidates[ADR]`, `conflicts[options]`, `open_for_curator{needs_decision, info}`, `sufficiency` |
| `critic.out` (5a, same-family) | orchestrator/moderator | `critic_verdict(pass|reject)` (tag the family, e.g. `claude`/`codex`), `break_attempt`, `hard_gates{...}`, `findings[§5.n/gate @loc, blocking|suggestion, route, finding_origin(introduced_by_delta\|pre_existing\|mixed\|n/a — n/a = finding on a NEW-page draft, no pre-existing target)]`, `checklist[1..15]`, `round` |
| `cross_critic.out` (5b, cross-family) | orchestrator/moderator | **same schema as `critic.out`** — `critic_verdict(pass|reject)` from a *different* family (`codex`/`gemini`/`claude`), `break_attempt`, `hard_gates{...}`, `findings[§5.n/gate @loc, blocking|suggestion, route, finding_origin(introduced_by_delta\|pre_existing\|mixed\|n/a — n/a = finding on a NEW-page draft, no pre-existing target)]`, `checklist[1..15]`, `round` — so the moderator aligns the two passes finding-by-finding |

**Fixed terminology:** `answerability` (Reader), `sufficiency` (Distiller), `relationship_verdict` (Comparator — NOT "route"; only the Distiller emits `route`). Verdict tokens `pass | reject`; thinness `thin`. The Critic receives `question.out` directly (its coverage gate needs the `QB*`/`QS*` IDs).

**Heading = key.** An agent's `<structured_returns>` section labels (e.g. `CLAIM INVENTORY`, `RELATIONSHIP VERDICT`, `HARD GATES`) **are** the contract keys above — the orchestrator parses by them, so labels must stay stable. (V1 reads the labelled Markdown blocks; V2 may serialize them to YAML — the keys are the same either way.)

