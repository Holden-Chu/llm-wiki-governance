# My Knowledge Base

<!-- GENERATED MIRROR of CLAUDE.md. Codex reads this file; Claude reads CLAUDE.md.
     Keep the two in sync — identical content, only the entry-point note differs.
     Edit CLAUDE.md, then mirror the change here. -->

> **Entry point for any Codex session that operates on this vault.** Rename this heading if
> you like — but keep it in sync with `vault.marker` in your `.vault-meta.toml` (the skills'
> preflight checks that this file carries that exact marker). Claude reads the sibling
> `CLAUDE.md` — keep the two files in sync.
>
> This is a TEMPLATE. Replace the placeholders (your name, topics, marker), then copy
> `.vault-meta.example.toml` → `.vault-meta.toml`. See `ONBOARDING.md`.

## Identity

Owner: **<Your Name>**. Put your bio / role / current projects / people in `context/about-me.md`.
Per-topic scope charter (Goal / Key Questions / Scope / Thesis): `context/wiki-purpose.md` — the
pipeline reads it every run to judge scope; it is curator-manual-only (the pipeline never writes it).

## Folder map

| Folder | What lives here | Read when |
|---|---|---|
| `context/` | Identity layer — about you, projects, people, conventions | Always |
| `raw/` | External captures — articles, transcripts, clips (immutable) | During `/ingest` only |
| `dialogs/` | AI conversations — saved discussions with summary + content | "did we discuss X" |
| `writings/` | Your own writing — notes, drafts | When you author content |
| `wiki/` | AI-curated knowledge — sources / concepts / entities / syntheses | "what is X" / curated answers |
| `_governance/` | Governance candidate queue (not wiki content) | Filed by lint / the Comparator / manually |

## Golden rules

1. **Before entering any folder, read its `instructions.md` first** (where present).
2. **`raw/` body is immutable** — never edit content. While `ingested: false`, `/tidy` may set a small frontmatter whitelist (`topic` / `tags` / `type` / `ingested`); `ingested` / `ingested_date` are set by Stage B. See `raw/instructions.md`.
3. **Curated `wiki/` is current truth.** Wikilinks are the primary knowledge graph.
4. **Every page has YAML frontmatter** — see `wiki/instructions.md` for the schema.

## The content workflows (global skills)

- **`/ingest`** — compile a `raw/` / `dialogs/` / `writings/` note into the wiki (tiers: fast / medium / deep; 5-role pipeline + cross-family critic). Run from the vault root.
- **`/query <question>`** — answer from the wiki (read-only; an approved crystallize may write back via the shared write path).
- **`/lint`** — health-check the wiki + governance resolution (`/lint governance`).
- **`/tidy`** — frontmatter / tag / body-format normalization.

**Standing authorization (multi-agent).** Invoking `/ingest` (deep) or `/lint governance` in this
vault is your standing request to spawn the five `ingest-*` role agents and the cross-family critic
analyzers — do not re-ask per run. Scope: only this pipeline's role agents + critic analyzers in this
vault. Where a runtime has no sub-agent mechanism, sequential execution is the sanctioned fallback
(not an abort).

## Write-back language & conventions

Conversation + page write-back language is configured in `.vault-meta.toml`
(`language.writeback_label`). The wiki write-back contract (body language / quoted-source kept verbatim /
inline technical terms) is governed by **`wiki/instructions.md` § Write-back language** — read every
ingest run.

## Frontmatter & naming

- File names are dateless `<slug>.md` (dates live in frontmatter). `lint` flags `^YYYY-MM-DD` prefixes.
- Required frontmatter on notes: `title`, `type`, `topic`, `created`, `updated` (the generated `index.md` / `log.md` / `tags.md` and the `instructions.md` maps carry none). Per-type extras in `wiki/instructions.md`.
- Prefer absolute wikilinks (`[[wiki/concepts/<slug>]]`).
