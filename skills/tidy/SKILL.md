---
name: tidy
description: Use when classifying knowledge vault notes, fixing empty topics or tags, normalizing frontmatter, batch-tagging raw imports, or growing the wiki taxonomy. Triggered by /tidy, /tidy path, /tidy filename, or /tidy --mode tags|format.
---

# Tidy Skill — Frontmatter Classification and Normalization

## Preflight — vault-root gate (every run, before anything else)

This skill is **global** but operates on knowledge-vault-relative paths (`wiki/`, `raw/`, `dialogs/`, `writings/`), so it is only correct when `cwd` is the knowledge vault root. Verify first; abort loud if not (same gate as `/ingest`):

1. **Resolve config.** Run `python3 ${CLAUDE_PLUGIN_ROOT}/lib/vault_meta.py --vault .` and read its resolved summary into context (`config source`/`mode`/`language_label`/`marker`/`folders`/critic policy). If it errors — canonical mode with a missing/invalid `.vault-meta.toml` — **abort loud** (never guess). These resolved values drive the rest of this run (the marker below; the report language).
2. cwd must contain **both** `wiki/instructions.md` and a root instructions file (`CLAUDE.md` **or** `AGENTS.md`) carrying the resolved **vault marker** (`vault.marker`). Missing either, abort and do not proceed, with:
   > ABORT: tidy must run from the knowledge vault root (cwd is missing `wiki/instructions.md` + the vault marker). `cd` to the vault root and retry.
3. Never substitute a guessed path or operate outside the verified vault.


## Purpose

`/ingest` (fast / medium / deep tier) extracts knowledge into the wiki. `/tidy` is upstream of that: it makes sure every note has correct `topic`, `tags`, and frontmatter shape **before** ingest reads it. This separation matters because:

- Tidy runs frequently (every time new captures arrive); ingest runs less often
- Tidy only touches frontmatter — cheap, safe, batchable
- Ingest is heavy (reads body, proposes multiple wiki/ pages, runs gated write-back) — keep it focused
- Web Clipper (and similar importers) leave `topic` / `tags` empty on capture; this skill is where that gap closes

## Trigger

- `/tidy` — scan all three folders (raw/, dialogs/, writings/) and process pending files
- `/tidy <folder>` — scope to one folder (e.g. `/tidy raw`)
- `/tidy <filename>` — scope to one file
- `/tidy --mode tags` — only fix `topic` / `tags`, skip schema validation
- `/tidy --mode format` — only validate schema, skip tag suggestions
- Default: both modes run together (`tags` first, then `format`)

**Manual-only:** This skill is invoked manually by the user. There is no scheduled / cron / weekly batch that runs `/tidy` unattended. This matters because the per-folder rules below assume that `/tidy` running on a file means the user has explicitly decided that file is ready to be classified — never an accidental drive-by.

## Inputs

- Files in `raw/`, `dialogs/`, or `writings/` that need classification or schema repair
- The taxonomy: `wiki/tags.md` (controlled vocabulary)
- The schema reference: `context/conventions.md` (per-type frontmatter requirements)
- The concept index: `wiki/concepts/` (signal for what topics are well-established)

## 6-Step Pipeline

### Step 1: Load taxonomy and schema

Before touching any file, read these two references in full so suggestions are grounded in the user's established vocabulary, not invented from thin air:

- `wiki/tags.md` — current controlled tag vocabulary (grouped by topic; with conventions like "lowercase, kebab-case, prefer ≤5 tags per page")
- `context/conventions.md` — per-page-type frontmatter schema (which fields are required for `source`, `concept`, `entity`, `synthesis`, `dialog`, `fleeting`, `spec`, `article`)

If either file is missing or empty, stop and report the situation. Without taxonomy and schema, classification is guesswork.

### Step 2: List pending files (per folder)

Build a list of files to process. The criteria differ by folder because the folders mean different things:

| Folder | What counts as "pending" |
|---|---|
| `raw/` | Files with `ingested: false` AND (`topic` missing/empty OR `tags` missing/empty OR frontmatter schema invalid). Files with `ingested: true` are **skipped** — they are locked per `raw/instructions.md`. |
| `writings/specs/` and `writings/articles/` | Files with missing `topic`, missing `tags`, or schema mismatch |
| `writings/fleeting/` | Files with missing `topic`, missing `tags`, or schema mismatch — same treatment as specs/articles. (The "Tags optional at first" guidance in `writings/instructions.md` is about the capture phase in Obsidian, NOT about /tidy behavior. By the time you invoke /tidy on a fleeting file, you have explicitly decided to process it — empty tags is a gap to close, not a setting to honor.) |
| `dialogs/` | Files with missing `topic`, missing `tags`, missing `status`, or schema mismatch |

Show the list to the user grouped by folder, with counts. Ask whether to process everything, a subset, or skip a category. Skipping is fine — the next run will catch them.

### Step 3: Read each file and compare with taxonomy

For each pending file, in one pass:

1. Read the body (you need content context to suggest tags accurately — title alone is not enough)
2. Read existing frontmatter
3. Identify what's missing or malformed:
   - **Missing `topic`** → propose from the active topic set (`topic-a` / `topic-b` / `topic-c` / etc., per `wiki/tags.md` groupings)
   - **Empty / missing `tags`** → propose from `wiki/tags.md` under the relevant topic group, plus the cross-topic group if applicable
   - **Schema mismatch** (e.g. missing `created`, wrong field for the page type) → note for repair in Step 5

Distinguish two kinds of tag suggestions:

- **Existing tag** — already in `wiki/tags.md`. Propose directly, no user confirmation needed for adopting it.
- **New tag** — not in `wiki/tags.md`. **This is a taxonomy-evolution decision, not just a classification call.** Surface it to the user as a separate question: "This file suggests a new tag `#X` under topic `Y`. Add to `wiki/tags.md` taxonomy, or use a closest existing tag instead?"

### Step 4: Confirm with user (batchable)

Present suggestions in a digestible form. For batch runs, group by file:

```markdown
📋 Classification suggestions pending confirmation

### raw/example-source-note.md
- topic: `topic-a` (auto-filled)
- tags: `#tag-a`, `#tag-b` (existing, auto-added)
- 🆕 New tag suggestion: `#tag-c` — add it to the topic-a subtopic of wiki/tags.md?

### dialogs/example-dialog.md
- topic: `topic-a`
- tags: `#tag-d`, `#tag-e`, `#tag-f` (existing)
- status: `resolved` (inferred from content, please confirm)
```

For each new tag/topic, the user has three responses:
- Approve → add to `wiki/tags.md` AND apply to this file
- Use existing alternative → user picks a substitute from current taxonomy
- Defer → record `proposed_tags: [...]` in this file's frontmatter; next lint pass will revisit

### Step 5: Write back frontmatter

Per-folder write rules (this is the part most likely to go wrong if you skim):

**`raw/`** — per `raw/instructions.md` whitelist (expanded):
- **Writable fields** (only while `ingested: false`):
  - `topic` (singular). If a stray `topics:` (plural) field exists, remove it.
  - `tags` (taxonomy values from `wiki/tags.md`).
  - `type` (add `type: source` if missing).
  - `ingested` (add `ingested: false` if missing).
  - Rename `source_url:` → `source:` (one-time alignment migration).
- **Never touch the body.** All other frontmatter fields (`title`, `author`, `published`, `description`, `source`, `created`, `note`, `sensitive`, …) come from Web Clipper / user and must not be overwritten.
- If file has `ingested: true`, skip and explain why. Even `topic` / `tags` are locked at that point. Do not bypass — this protects the invariant that ingested content is frozen.

**`dialogs/`** — strict mode with hard preservation:
- May write: `topic`, `tags`, `status`, `dialog_type` (the last only if absent — add it per `dialogs/instructions.md`'s enum, e.g. `decision-rca | exploration`; never overwrite an existing value).
- **Must preserve untouched**: `participants`, `date`, `last_updated`, **`dialog_type` (once set)**.
- Rationale: those pipeline/identity fields desync the dialog from its source tooling or mis-type it if broken. `dialog_type` is a known field — **never flag it as schema drift or strip it** (R11). If any preserved field is already malformed, do NOT attempt to "fix" it — flag to the user and stop.

**`writings/fleeting/`** — strict mode (same as specs/articles):
- May write: `topic`, `tags`, schema repairs
- Empty `tags` IS a gap to close — when /tidy runs on a fleeting file, the user has explicitly decided to process it. Treat empty tags the same as in any other folder.
- Rationale: `/tidy` is a manual-only skill. There is no scheduled batch that scans fleeting/ unattended. So the "Tags optional at first" guidance in `writings/instructions.md` applies only to the Obsidian capture moment, not to this skill's behavior.

**`writings/specs/` and `writings/articles/`** — strict mode:
- May write: `topic`, `tags`, schema repairs
- Preserve `status` (it tracks lifecycle — draft / in-review / shipped / archived)

**Schema repairs (format mode)** for all folders:
- Use `context/conventions.md` as the authority on per-type required fields
- Common repairs: add missing `created` (infer from filename or file ctime), normalize date formats to `YYYY-MM-DD`, fix `type` if obviously wrong
- **wiki governance fields are known — never flag as drift or strip**: `confidence`, `depth` (`shallow|medium|deep`), `review_mode` (`supervised|autonomous`), `evidence_class`, `last_reviewed`, `superseded_by`, `supersedes`, `deprecated` (authority: `conventions.md` + `wiki/instructions.md` §Governance fields).
- **Never scan `_governance/` or `_proposals/`** — they are pipeline working-state, not notes; their schemas (incl. the candidate `kind: structural|redistill`, R27) live in the ingest spec §11.1, not here, so tidy/tidy never flags them.
- Never invent values you can't infer — ask the user

### Body-format normalization (tidy, R22 — format only, never content)

Body-format normalization extends the frontmatter `tidy`. **Content is never touched** — words, numbers, claims, ordering all preserved.
- **`dialogs/` and `writings/`** (mutable): free to normalize whitespace, heading levels, list markers, stray-fence repair.
- **`raw/`** (capture, near-immutable): **only while `ingested: false`**, **format only** — whitespace / line-wrap / fence repair with **every word byte-for-byte, typos included** (`raw/instructions.md` §Hard-rules carve-out). `git` diff is the backstop (zero word changes); `autonomous` flags it for human diff review. Once `ingested: true` the body is fully locked. *(The `vault-write-guard` hook still blocks raw body edits strictly — git review is the live enforcement until the hook learns byte-preservation.)*
- **`wiki/`** is **not** tidy's surface — wiki bodies are owned by ingest Stage B.

After writing, do NOT mark anything as `ingested: true` — that flag flips only in ingest's Stage B write-back, not here.

### Step 6: Final report

Respond in the vault's **write-back language** (`language.writeback_label`, resolved at preflight) with a structure like:

```markdown
✅ Tidy complete

Processed N files:
- raw/: 5 had topic/tags filled in
- dialogs/: 2 had status filled in
- writings/fleeting/: 1 schema fix (remaining tags couldn't be inferred — left for lint to re-review)

Taxonomy evolution:
- Added `#tag-c` to wiki/tags.md (topic-a subtopic)
- Did not adopt `#tag-g` for now, marked as proposed_tags for lint to re-review

Skipped:
- raw/example-already-ingested.md (already ingested:true, locked per the whitelist rule)

Next-step suggestions:
- 5 raw/ files now have tags filled in; you can run /ingest (fast / medium / deep) to bring them into the wiki
```

## Failure modes & handling

| Situation | Handling |
|---|---|
| `wiki/tags.md` or `context/conventions.md` missing | Stop. Report and ask the user where the taxonomy / schema lives. Do not guess. |
| `raw/` file has `ingested: true` | Skip the file. Report: "This file is locked (already ingested). Edits would require an explicit unlock first." Do not bypass. |
| `dialogs/` file has malformed `participants` / `date` / `last_updated` | Do NOT try to repair these fields. They are AI-pipeline-owned. Flag to user and let them decide whether to fix manually. |
| User rejects all new tag proposals on a file | Apply only the existing-tag suggestions. Record rejected proposals as `proposed_tags: [...]` in frontmatter so lint can revisit. |
| File has body that is still very short / clearly mid-draft (e.g. a fleeting note with 2 lines) | Suggest minimal frontmatter (topic + 1–2 confident tags); flag the brevity in the report so user can decide whether to wait until the note is fuller. Do not refuse to tidy — user invoked /tidy, so they want it processed. |
| File has body but no frontmatter at all | Confirm `topic` with user, then add minimal frontmatter (title from filename, type from folder, created from file ctime, plus the topic/tags being added). |
| Two equally plausible existing tags fit (e.g. `#tag-a` vs `#tag-b`) | Suggest both with one-line reasoning each; let user pick. Do not silently pick "the more popular one". |
| User runs `/tidy` and no files are pending | Report cleanly: "No pending files. Taxonomy is healthy." (This is success, not failure.) |

## Golden rules

1. **Only modify frontmatter. Never touch the body.** Classification is metadata work; content is sacred.
2. **New tags require user confirmation before entering `wiki/tags.md`.** A taxonomy that grows automatically becomes incoherent fast. The user is the only authority on what belongs in the vocabulary.
3. **`raw/` immutability defers to `raw/instructions.md`.** The tidy whitelist exists only because that file explicitly grants it; once `ingested: true`, the whitelist no longer applies and the file is fully locked.
4. **`dialogs/` AI-pipeline fields (`participants`, `date`, `last_updated`) are off-limits.** Touching them desyncs the dialog's external sync (if you keep one).
5. **Existing taxonomy > new taxonomy.** If an existing tag fits with 70% accuracy, prefer it over proposing a more precise new one. Taxonomy churn has real cost.
6. **Respond to the user in the vault's write-back language** (`language.writeback_label`, resolved at preflight). Match the vault's conversation convention (per `context/conventions.md`).
7. **Append to `wiki/log.md`** when the run finishes:
   ```
   ## [YYYY-MM-DD HH:MM] tidy | scope: <folder or "all"> | mode: <tags|format|both> | processed: N | new_tags: [...] | skipped_locked: M
   ```

## Anti-patterns (do not do this)

- ❌ Skimming the body and tagging from the title — produces shallow, mis-aligned tags
- ❌ Silently inventing new tags without user confirmation — taxonomy bloat
- ❌ "Fixing" `dialogs/` AI-pipeline fields because they look wrong — they may be intentionally shaped
- ❌ Touching the body to "improve formatting" — out of scope; that's content work, not classification
- ❌ Bypassing the `ingested: true` lock on `raw/` because the user said "just do it" — the lock is a structural invariant, not a preference
- ❌ Skipping `writings/fleeting/` because tags are empty — `/tidy` is invoked manually, so empty tags is a gap the user wants closed, not a setting to honor
