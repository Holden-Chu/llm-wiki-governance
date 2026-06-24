# Lint governance orchestration — diagnostic-end run-ledger + boundary (WS7)

> the only true structural gap: lint's **diagnostic end** lacks orchestration (cross-session resume, diagnostic→repair handoff, run-ledger). This file defines the skeleton.
> Governance **execution details** (precise route-vocabulary semantics, §11.7 link-rewrite edge cases, debate-trigger strategy) still point to `${CLAUDE_PLUGIN_ROOT}/pipeline/mode-governance.md` (§11), marked just-in-time.
> Governance engine = ingest's 5 `ingest-*` agents in `mode: governance` (spec §11.6) — lint only orchestrates, it does not create another agent.

## A. `_lint_runs/` vs `_governance/` ownership boundary (§7.0)

| Aspect | `_lint_runs/<id>/` (added by this file) | `_governance/` (spec §11.1) |
|---|---|---|
| Owner | state of one lint **diagnostic** run + finding tracking | governance-candidate **queue** (three producers) |
| Content | `STATUS.md` run-ledger + `findings.yaml` handoff | `G-*.md` candidates (structural / redistill) |
| Lifecycle | cross-session resume; clearable after the run terminates (audit in log.md) | open→triage→resolve→delete (§11.1) |
| Write authorization | §3 **unguarded work-state** (not wiki/canonical), no `.write-auth.json` needed | governance write-back to wiki goes through §11.7 (`governance-stageb` write-auth) |

**Forbidden (boundary — enforcement target)**:
1. `_lint_runs/` **must not** write `wiki/` knowledge pages, `index.md`, `log.md` (that is governance Stage B §11.7's job, not the diagnostic end).
2. `_lint_runs/` **must not** directly change a `_governance/` candidate's `status` (the candidate lifecycle is managed by §11.4 triage / §11.7 write-back) — the diagnostic end only **produces** findings and **proposes** filing them into the queue.
3. finding → `_governance/` candidate conversion: diagnostics produce a finding (stored in `_lint_runs/`), and only **with human consent** is it filed as `G-*.md` (§11.1 producer `provenance: lint`) — never bypassing the queue.

## B. run-ledger `_lint_runs/<id>/STATUS.md` (§7.1)

```yaml
run_id: <YYYY-MM-DD>-<slug>      # unique; underscore directory is not Obsidian content
mode: health-check | governance
current_phase: scan | triage | repair | writeback | closed
next_action: "<human-readable next step>"
findings_total: N
findings_open: M
resume_from: <phase>             # cross-session: next time resume from this phase
gate_state: "<tier verdict / write-auth status summary>"
```

## C. finding → repair handoff (`_lint_runs/<id>/findings.yaml`, §7.1)

```yaml
- finding_id: F-NN
  check: "13.0 | 13a-f | 14 | 15 | 4 | 7 | ..."   # source check
  page: "wiki/..."
  severity: FAIL | advisory
  classification: redistill | structural | mechanical-repair | tag-review
  status: open | filed | repaired | dismissed
  routed_to: "_governance/G-... | ingest-redistill(§9 Stage B) | lint-repair | null"
```

State machine: `open` → (human consent) → `filed` (structural→`_governance/`; redistill→`/ingest` §9) | `repaired` (mechanical→`lint-repair` write-auth) | `dismissed`. A B-gate FAIL lands at this `routed_to` (no longer "only a verbal agreement").

## D. Governance orchestration sequencing (§7.2 — details in `${CLAUDE_PLUGIN_ROOT}/pipeline/mode-governance.md`)

detect (lint §13e) → file `_governance/` candidates (§11.1) → triage (§11.4 fast/medium/deep) →
fast = route whitelist (§12.3) | medium/deep = spawn 5 `ingest-*` agents `mode: governance` (§11.6) →
critic gate (§9.5) → Stage B §11.7 link-network rewrite → dead-link verify.
(route vocabulary, debate triggers, link-rewrite edge cases = just-in-time, see mode-governance.md.)

## E. enforcement (§7.3)

Before governance write-back, run `${CLAUDE_PLUGIN_ROOT}/skills/lint/scripts/check_governance_ready.py <_governance/G-*.md>`: it verifies
(1) the candidate `status` is triaged, (2) medium/deep has `## Debate artifacts` (including the tier's verdict(s)),
(3) write-auth is ready (`event: governance-stageb`, via `write_auth.py`) — **any missing item blocks** (addressing the root cause "the only effective gate is a human").
