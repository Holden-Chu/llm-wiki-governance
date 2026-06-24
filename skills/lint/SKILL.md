---
name: lint
description: Use when health-checking the knowledge vault knowledge base, including stale raw items, fleeting notes, ongoing dialogs, dead wikilinks, orphan pages, missing concept pages, contradictions, tag health, schema drift, or governance candidates.
---

# Lint Skill — Knowledge Base Health Check and Diagnostic Report

## Preflight — vault-root gate (every run, before anything else)

This skill is **global** but operates on knowledge-vault-relative paths (`wiki/`, `raw/`, `dialogs/`, `writings/`), so it is only correct when `cwd` is the knowledge vault root. Verify first; abort loud if not (same gate as `/ingest`):

1. **Resolve config.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/lib/vault_meta.py --vault .` and read its resolved summary into context (`config source`/`mode`/`language_label`/`marker`/`folders`/critic policy). If it errors — canonical mode with a missing/invalid `.vault-meta.toml` — **abort loud** (never guess). These resolved values drive the rest of this run (the marker below; the report language).
2. cwd must contain **both** `wiki/instructions.md` and a root instructions file (`CLAUDE.md` **or** `AGENTS.md`) carrying the resolved **vault marker** (`vault.marker`). Missing either, abort and do not proceed, with:
   > ABORT: lint must run from the knowledge vault root (cwd is missing `wiki/instructions.md` + the vault marker). `cd` to the vault root and retry.
3. Never substitute a guessed path or operate outside the verified vault.


## Contents

- **Preflight** — vault-root gate
- **Trigger** · **Two modes** (health-check default + governance resolution)
- **Governance resolution flow** (`/lint governance`)
- **Checks**: 1 backlog · 2 fleeting · 3 dialogs · 4 dead-links · 5 orphans · 6 missing-concepts · 7 contradictions · 8 tag-health · 9 low-confidence · 10 legacy · 11 proposed-concepts · 12 article-docs · 13 epistemic page-type (13.0 hard-gate · 13a–13d depth · 13e governance candidates · 13f prose-voice) · 14 schema · 15 entry-file drift
- **Report format** · **log append** · **golden rules**

## Trigger

- User types `/lint` (full scan) or `/lint <scope>` (scoped, e.g. `/lint sources`)
- **`/lint governance [G-ids]`** runs the governance **resolution** mode (below) instead of the health-check
- Recommended cadence: weekly

## Two modes — health-check (default) + governance resolution (R21)

`/lint` runs the **health-check** (the Checks below → report → optional user-approved mechanical repair). **`/lint governance`** runs the **governance resolution** layer — absorbed from ingest (R21): lint now both *detects/files* governance candidates (§13e) **and** *resolves* them, closing the detect→resolve loop in one skill. `/ingest` is left as pure extraction (fast/medium/deep).

### Mode: governance resolution (`/lint governance`) — resolve the `_governance/` queue (spec §11)

**Governance flow at a glance** (navigation overlay; authoritative detail in spec §11):

```
detect (lint §13e) → file _governance/ candidate (§11.1) → triage (§11.4)
   ├─ fast        : route whitelist (§12.3, no content move) ───────────┐
   └─ medium/deep : 5-role debate (§11.6) → critic gate (§9.5) ─────────┤
                                                                         v
                      Stage B link-network rewrite (§11.7) → dead-link verify
```

Resolves page-evolution problems **between existing wiki pages**. Schema, routes, and the write contract live in **`${CLAUDE_PLUGIN_ROOT}/pipeline/mode-governance.md`** (§11; `§N` anchors preserved — locate via the Section Map in `distillation-pipeline.md`) — read it before running; this section only sequences. **Diagnostic-end orchestration** (run-ledger `_lint_runs/`, finding→repair handoff, the `_lint_runs/`↔`_governance/` boundary, and the `check_governance_ready.py` write-back enforcement) → **`references/governance-orchestration.md`** (WS7). **The role agents are shared with ingest** (`ingest-*`, spawned in `mode: governance`) — R21 renamed but did **not** split the engine; lint is simply the orchestrator for the governance path.

**Preflight (same gate as ingest's deep tier).** Detect subagent capability + standing authorization: the vault root instructions (`CLAUDE.md`/`AGENTS.md` workflows section) authorize spawning the `ingest-*` agents in `mode: governance` under `/lint governance` — do not re-ask per run. Subagents available (Mode 1/2) but no authorization → **ABORT + ask once**; no subagent mechanism (Mode 3) → sequential fallback (not an abort); ambiguous → fail-closed. **`kind: redistill` candidates are NOT resolved here** — route them immediately to `/ingest` (single-page re-distill via §9 Stage B); they never enter triage or the debate (§11.1).

1. **Load**: the `structural` candidates named (or list `open` ones), every page in their `pages`, and those pages' anchor sources. Bundle related candidates. (Any `kind: redistill` candidate was already handed to `/ingest` in preflight.)
2. **Triage** (`structural` only; if not yet triaged): the fast/medium/deep/dismiss table — AI proposes, Curator batch-confirms (§11.4; fast admission = the §12.3 route whitelist — content-moving routes floor at deep).
3. **Fast tier**: whitelisted route + Curator approval (autonomous: whitelist + report) → straight to step 5. No debate. Voidable per §12.1.
4. **Medium / deep tier**: **spawn the five dual-mode `ingest-*` role agents with `mode: governance`** (§11.6) — same machinery as deep extraction, governance I/O. In-session sequential phases are a **fallback only** for runtimes without subagents (Codex CLI), with both critic passes external. Pass each role the G-IDs + `pages[]` + the candidate file's line-level Evidence + the prior roles' outputs — §11.6 holds the authoritative per-role I/O table. Critic stage = the tier's gate (`deep`: two-family + moderator; `medium`: one same-family pass — R26). Persist proposal + verdicts into the candidate file's `## Debate artifacts`.
5. **Write-back**: per-candidate Curator approval (autonomous: the tier's critic gate, §2) → the **§11.7 link-network rewrite contract**: re-read every page + inbound holder → **last preflight act: generate the write-auth artifact (spec §3, `event: governance-stageb`, complete manifest = pages + every inbound-rewrite holder + `index.md` + `log.md`)** → content moves → frontmatter ops (`aliases`/`supersedes`/`superseded_by`) → link rewrites → deletions → index/log → candidate closure → dead-link verify → **delete the artifact as the batch's final act**. One vault git commit per batch = the rollback unit.

**Autonomous governance (`review_mode: autonomous`) — same backstop as extraction (spec §9 duty 8, R28):** any critic reject or cross-family DISAGREE → **auto-defer, never write** (B1 fail-closed); content-moving routes still **floor at deep** (B3); no inline human block (F-A10). The run ends with an **R4-expanded close-out report**: **Written**[page · route · tier] · **Deleted/Merged**[page · former real-inbound count] · **Deferred**[candidate · reason · `kind`] · a `medium` weak-gate flag · the `git revert` reminder. That report + git revert is the human backstop.

## Checks (detail → `references/health-checks.md`)

| # | Check | Layer |
|---|---|---|
| 1 | Inbox backlog (raw/ `ingested:false` >14d) | mechanical |
| 2 | Stale fleeting notes (>30d) | mechanical |
| 3 | Stuck ongoing dialogs (>14d) | mechanical |
| 4 | Dead wikilinks | mechanical |
| 5 | Orphan pages | mechanical |
| 6 | Missing concept pages | heuristic |
| 7 | Contradiction detection | semantic |
| 8 | Tag health (propose-only; never writes `tags.md`) | mechanical+semantic |
| 9 | Low-confidence pages | mechanical |
| 10 | Deprecated patterns / legacy folders | mechanical |
| 11 | Stale proposed concepts/entities | mechanical |
| 12 | Article process-docs lifecycle | mechanical |
| 13 | Epistemic page-type lint (13.0 hard-gate · 13a–d depth · 13e governance candidates · 13f prose-voice) | semantic |
| 14 | Wiki schema canonical-field lint | mechanical |
| 15 | Vault entry-file drift (CLAUDE.md vs generated AGENTS.md) | mechanical |

For each detection's logic, report section format, and `§` references see `references/health-checks.md`. 13f prose-voice uses `${CLAUDE_PLUGIN_ROOT}/lib/codename_detector.py`.

## Report format

Respond in the vault's **write-back language** (`language.writeback_label`, resolved at preflight) with a structure like:

```markdown
# Lint Report — YYYY-MM-DD

## 🚨 Urgent items (≥14 days)
- raw/ backlog of N items [list]
- dialogs/ ongoing over 14 days: M items [list]

## 🕰️ Transition zone check
- writings/fleeting/ over 30 days: K items — suggest promote or delete [list]
- shipped + 60 days article process docs: N items — suggest promote to wiki/ or delete [list]
- shipped + 30 days article _variants: M items — suggest delete (unless marked as a positive reference) [list]
- shipped but no process trail articles: K items (advisory) [list]

## 🚨 Failing (incomplete-criteria FAIL — missing a hard-gate required item)
- [type] [[wiki/...]] missing [criterion] [list]

## 🔧 Governance candidates (governance → `_governance/` queue → resolved by `/lint governance`, this skill)
- Newly detected candidates: [type + pages + line-level evidence]
- Queue status: open N / triaged-but-unresolved M (open >30 days specially flagged)
- Triage pre-assessment table (fast / medium / deep / dismiss + reason + suggested route, related items grouped)
- After user consent → write to `_governance/G-*.md` (provenance: lint)

## ⚠️ Wiki health
- Dead links: M
- Orphans: K
- Missing concept pages: ...

## 💡 Improvement suggestions
- Tag #X used only once, suggest merging into #Y
- ...

## ✅ Healthy items
- index.md / log.md in sync
- ...

## Next-step action checklist (lint skill performs repairs after user confirmation)
- [ ] Fix dead link: [[wiki/sources/A]] line 12 → ?
- [ ] Create [[wiki/concepts/X]]
- [ ] Merge #foo and #bar
```

**Important:** `lint` **only generates a report; it never modifies files automatically**. The user confirms items one by one, and only then does `lint` execute the repair. After the per-item confirmations and **before the first repair write**, generate the write-authorization artifact (`<vault>/.write-auth.json`, `event: lint-repair`, targets = every file the confirmed repairs touch — see the ingest spec §3); delete it when the repair batch is done.

### Pre-fix dry-run requirement (show full context, not just patterns)

Before requesting user approval on any fix, the action item **must include the full surrounding line** (the raw markdown context), not only the `file:line` reference and the matched pattern. Many lint findings are context-sensitive — for example, a wikilink inside a markdown table row legitimately requires `\|` escape, while the same wikilink in prose does not. The user cannot judge a fix without seeing the context.

Bad item (insufficient):
```
- Fix backslash error: wiki/syntheses/note-classification-strategies.md L44, `\|` → `|`
```

Good item (sufficient):
```
- wiki/syntheses/note-classification-strategies.md L44 — `\|` in:
    `| [[wiki/sources/X\|alias]] | column-2 content |`
  This is inside a markdown table row. Proposed change: ? (note: the `\|` is required to escape the table column separator; this may not be a real error)
```

When the action item itself makes the user pause, that is the point — better to over-show context than to ask the user to approve a one-liner that hides the real situation.

## Append log.md

```
## [YYYY-MM-DD HH:MM] lint | scope: full | found: N dead, M orphans, K backlog, J contradictions, S stale-fleeting, D ongoing-dialogs
```

## Improvised detection is a hypothesis, not a finding

Some checks in this skill require detection logic that the spec does not fully prescribe (e.g. "scan for terms mentioned in 3+ pages"). When you build such detection on the fly — shell scripts, regexes, ad-hoc grep pipelines — the output of that detection is a **hypothesis about what is wrong**, not a confirmed finding.

Mark these findings explicitly in the report as "improvised detection" so the user knows the result is only as reliable as the detector. Two corollaries:

1. **Show the user the detection logic** (the regex / script / criterion) alongside the finding, not just the result. The user must be able to spot a buggy detector before approving fixes built on its output.
2. **A finding that contradicts observable reality is a tool bug, not weird data**. Example: "dead link" extractor reports 5 dead links, but `ls` shows all 5 files exist. The correct response is to fix the extractor, not to puzzle over why the files are "weirdly present." This rule prevents an entire class of confident-but-wrong report.

## Golden rules

1. **Report only; never modify autonomously** — the user must confirm each item.
2. **Find the root cause, not just symptoms** — instead of "N dead links", say "this batch is due to file X being renamed".
3. **Suggestions must be actionable** — not "consider tidying up", but "on line 12, change `[[A]]` to `[[B]]`".
4. **Warnings should not be alarmist** — knowledge base health is a progressive improvement, not a perfection target.
5. **Findings must be framed as candidates, not verdicts** — a confident label ("backslash escape error: 7 occurrences") pre-decides the outcome. Use "7 instances of `\|` flagged for review — see context for each" instead.
6. **When in doubt, show the line, not the pattern** — the markdown context around a finding usually answers the question "is this really an error" before the user does.
