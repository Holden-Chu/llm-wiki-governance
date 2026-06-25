# Onboarding — set up your knowledge vault

1. **Copy this `templates/vault/` skeleton** to where your knowledge vault will live
   (e.g. an Obsidian vault, a plain folder, a git repo).
2. **Copy the config**: `.vault-meta.example.toml` → `.vault-meta.toml` in your vault root.
   Edit `user.display_name`, `language.writeback_label`, `vault.marker`, and the folder names.
3. **Match the marker**: make sure this vault's root `CLAUDE.md` (or `AGENTS.md`) first heading
   equals `vault.marker` in your config. The skills' preflight aborts loud if it doesn't match.
4. **(Optional) canonical mode**: drop an empty `.llm-wiki-managed` file next to `.vault-meta.toml`
   so a missing/invalid config **fails loud** instead of silently using neutral defaults.
5. **Define your topics** in `wiki/instructions.md` § Active topics. Optionally draft a
   Goal / Scope / Thesis block per topic in `context/wiki-purpose.md` (the pipeline reads it to
   judge scope; start empty and fill it in as a topic matures).
6. **Install the pipeline** — as a Claude Code plugin (`/plugin marketplace add` then
   `/plugin install`), or point your runtime at the repo's `skills/` and `agents/`. Requires
   Python 3.11+ for the config loader. Then (recommended) run `hooks/install.sh` to install the
   write-gate hooks — without them the Stage A/B isolation is convention-only, not machine-enforced.
7. **Choose your critic posture** — if you don't have all three analyzer CLIs, keep
   `critic.gate.cross_family_unavailable = "downgrade"` (the default). Set `"block"` for strict
   cross-model review.
8. **Try it**: `/ingest` `raw/example-source-note.md`, then `/query` something about it.
