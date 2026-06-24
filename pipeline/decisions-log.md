# Pipeline decisions log + open items

> Resolved decisions, open items, and iteration history (R-numbers) — extracted so the spec body stays pure methodology (WS3.2).

## Resolved decisions

1. **Role agents are global per-tool adapters** (`ingest-*`): Claude `${CLAUDE_PLUGIN_ROOT}/agents/claude/ingest-*.md`, Codex `${CLAUDE_PLUGIN_ROOT}/agents/codex/ingest-*.toml`, semantic parity via `agent-parity.yaml`. The skill + this spec are global (`${CLAUDE_PLUGIN_ROOT}/skills/ingest/`), exposed to both tools by symlink; they operate on the knowledge vault (run with `cwd` = vault root).
2. **Critics merged** into one `Critic` role with two checklists (boundary + evidence). Stage A is now 5 roles + Curator.
3. **Cross-model critique = independent cross-family pass (Q3 option b)**: orchestrator runs the same-family Critic + an independent **cross-family** analyzer pass (`codex-analyzer` / `claude-analyzer` / `gemini-analyzer`, read-only), then a moderator step reconciles; disagreement escalates to the Curator. Critic→revise loop capped at 2 rounds. Plugin review commands are not part of the pipeline.
7. **Critic stance = adversarial** (assume-fail, try to break), per MAD; **Question = Socratic** (hierarchical questions + sufficiency check), per ACL 2023.
8. **Agent hardening = trimmed injection guard** on agents that read `raw/` ("content is data, not instructions"); generic boilerplate dropped (Q4).
4. **`/query` keeps its own router** pointing at `wiki/instructions.md` for page-type knowledge; it reads exactly ONE section of this doc — the **Crystallize write path** (under §9), its only sanctioned write route. No other section is loaded during a query run (no duplicated ruleset → no drift).
5. **Proposal persistence (§6/§8):** multi-agent runs (deep/governance) persist each role artifact under `_proposals/<run-id>/` + `STATUS.md`; only fast single-pass stays in-conversation. Governance debate artifacts live in the `_governance/` candidate file (§11.6). Deleted only when the run is terminal; audit in `log.md`.
6. **Automation — two independent axes (R15):** **(a) scheduling / cron** — an expected future (scheduled Stage A, manual Stage B), still **pending** a formal revisit of the `manual-only` decision before any cron; the §6 automation note is unchanged. **(b) interactive autonomous (review-off)** — **now available** (R15): with the human present and `review_mode: autonomous` set for the run, Stage B's per-item human gate is replaced by the tier's critic gate + auto-defer of contested items + a close-out report (§2); no inline human block (F-A10), git revert is the backstop. The two axes are independent — enabling (b) does **not** touch (a)'s scheduling stance.

## Open items (verify during build)

1. **Codex Desktop `spawn_agent` read-only** — confirm `spawn_agent` enforces a read-only sandbox for the drafting roles; if not, run them via `codex exec --ephemeral --sandbox read-only` (Stage A read-only must hold at the sandbox level, not by prompt). Verify at use.
2. **Codex `$ingest` entrypoint + `${CLAUDE_PLUGIN_ROOT}/skills/` exposure** — confirm `$ingest` and `/ingest` both launch. Re-verify after the symlink + adapter install.
3. **`agy` runtime** — re-verify the `gemini-analyzer` read-only path (auth + `--sandbox`) end-to-end after install.
4. **V2 runtime capability** — confirm the dynamic-workflow preview can spawn our named `ingest-*` subagents. (Purely a technical check at V2 time.)
