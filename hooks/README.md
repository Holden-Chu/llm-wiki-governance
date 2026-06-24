# Vault write-path hooks

These hooks make the pipeline's **Stage A read-only / Stage B gated-write** contract
mechanical instead of advisory. They are runtime-agnostic (Claude Code + Codex CLI + git)
and detect the vault root from a marker (`.vault-meta.toml` or `.llm-wiki-managed`) — no
hard-coded path. Install with `hooks/install.sh <your-vault-root>`.

## The hooks

| Hook | Event | Class | What it does |
|---|---|---|---|
| `vault-write-guard.sh` | PreToolUse | enforcer | Blocks a wiki knowledge write (`wiki/{sources,concepts,entities,syntheses}/**`, `index.md`, `log.md`) unless a valid `.write-auth.json` authorizes it; enforces `raw/` immutability; protects the scope charter (curator-manual only). Claude: hard `exit 2`. Codex `apply_patch`: advisory unless your Codex build's PreToolUse deny is verified. |
| `vault-write-postcheck.sh` | PostToolUse | enforcer-repair | Backstop for runtimes that cannot deny at PreToolUse: re-checks auth right after a write and **reverts** an unauthorized guarded page within the turn (tracked → `git checkout HEAD`; untracked → remove). |
| `vault-pre-commit.sh` | git pre-commit | enforcer | The runtime-agnostic hard edge: a staged knowledge page must be covered by a valid `.write-auth.json` target **or** referenced in the staged `wiki/log.md`; rejects a staged `.write-auth.json`; frontmatter + codename sanity. |
| `vault-session-context.sh` | SessionStart | observer | Injects active campaign verdicts + open governance-candidate count when a session starts in the vault. |
| `vault-stop-check.sh` | Stop | observer | End-of-turn advisory: wiki pages dirty while `log.md` untouched; leftover `.write-auth.json`. |

Threat model: **LLM drift, not a deliberate adversary** — the hooks make unsanctioned writes
visible, auditable, and (PostToolUse) self-reverting; they are not a cryptographic boundary.

## The `.write-auth.json` contract

A sanctioned write batch generates a short-lived authorization artifact (gitignored, deleted
as the batch's final act). See `.write-auth.example.json`. Fields:

- `event` — one of `distill-stageb` · `governance-stageb` · `query-crystallize` · `lint-repair` · `curator-manual`
- `targets[]` — exact relative paths the batch is allowed to write (pages + `index.md` + `log.md` + every link-rewrite holder)
- `created` — ISO-8601 timestamp
- `ttl_minutes` — validity window (default 30)
- `run_id` — the run that owns it

Generate it with the shipped helper:

```
python3 lib/write_auth.py generate distill-stageb <run_id> wiki/sources/x.md wiki/index.md wiki/log.md
```

The guard validates: `event` is sanctioned, TTL not expired, every guarded target listed.
Fixtures live in `hooks/test_vault_pre_commit.sh` (valid / expired / wrong-event / missing /
unreferenced) and `hooks/test_vault_postcheck.sh` (drift revert / authorized keep).
