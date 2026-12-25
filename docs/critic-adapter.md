# Cross-family critic — the adapter contract

The deep tier runs **two independent critic passes on two different model families** plus a
moderator. This is the MAD pattern (Multi-Agent Debate): two independent agents with
different blind spots beat one agent critiquing its own draft (Degeneration-of-Thoughts).
The same-family `Critic` agent is one pass; an independent **cross-family analyzer** is the
other. This page is the contract for plugging in your own analyzer.

## Why a *different* family

A single family critiquing its own draft filters its own blind spots — it rubber-stamps.
The cross pass MUST come from a family **different from the one that drafted**:

- `same_family` is **runtime-derived** = the family of the runtime that produced the draft
  (Claude Code → `claude`; Codex → `codex`). It is not configured.
- The available analyzer pool is `critic.gate.cross_families` in your `.vault-meta` (e.g.
  `["codex", "claude", "gemini"]`). The cross pass picks a family from that pool **different
  from `same_family`**.

## Adapter contract

A critic analyzer is a **read-only** wrapper around a CLI from another family. It must:

| Aspect | Requirement |
|---|---|
| **Input** | the candidate drafts/deltas + the §5 reject conditions (the focus) + the Stage-A framing sentence ("this is a proposal; the vault is intentionally unwritten — judge the artifacts as text, not as disk truth"). |
| **Output** | a verdict in the **same schema as the same-family Critic** (so the moderator can align findings one-to-one): per-finding `{severity, location, why, suggested_fix}` + an overall `pass | reject` + `verdict_provenance`. |
| **Sandbox** | read-only on every call, enforced by the CLI's own flags or permission rules and never by the prompt alone. The analyzer never writes. The shipped flags live in `bin/cross_critic.py`: `codex` uses its read-only OS sandbox, `claude` exposes only Read, Glob and Grep, and `agy` runs with auto mode off and deny rules for writes, shell, URLs and MCP (`agy --sandbox` alone still lets it write files). |
| **Provenance** | record `family`, `command_form`, `exit_status` so a stand-in family is never mislabelled as the requested one. |

See `agents/claude/*-analyzer.md` and `agents/codex/*-analyzer.toml` for the shipped adapters
(codex / claude / gemini). They all call the shared runner `bin/cross_critic.py`. To add your own:
write a read-only wrapper for your CLI that meets the table above, then add its family name to
`critic.gate.cross_families`.

CLI defaults change between releases, so check the real behavior after installing or updating an
analyzer CLI: `python3 bin/live_readonly_check.py [codex] [claude] [gemini]` asks each one to write
into a throwaway repo and fails if anything changed. It calls real models; the offline tests
(`python3 bin/test_cross_critic.py`) do not.

## The hard rule: never self-analyze

When no valid cross-family pass can run (the family isn't installed, the CLI hangs, the
sandbox blocks it), the pipeline follows `critic.gate.cross_family_unavailable`:

- **`downgrade`** (OSS default): the deep run drops to `medium` — one same-family critic, no
  cross pass, written as `depth: medium` with `downgraded_from: deep`.
- **`block`**: the proposal stays in Stage A (the gate is unmet); nothing is written.

What it must **never** do is fall back to the drafting family reading its own draft as the
"cross" pass — that is the self-confidence pass MAD exists to prevent. A failed cross pass
reports `UNAVAILABLE` and the config decides; it never degrades into self-analysis.

**Verifying the invariant.** Critic dispatch is orchestrated by the pipeline prose (it is not
a single callable function), so "the cross critic was a different family / was not invoked
when only the same family is available" is asserted in an end-to-end run, not a unit test:
the run's `verdict_provenance` must show `critic.family != same_family`, or — when only the
same family is reachable — show the config-driven downgrade with **zero** cross-critic
invocations. The shipped `agents/*/` adapters and `distillation-pipeline.md` §7 encode the
rule; CI checks that the rule and the config gate are present.
