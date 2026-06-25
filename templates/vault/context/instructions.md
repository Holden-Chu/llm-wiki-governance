# context/ — Always-Loaded Identity Layer

Durable facts about you that the AI should know before any meaningful work. Always loaded; the
pipeline reads `context/` but does not write it.

## When to read

- At the start of any session.
- When you mention a project, person, or convention by name.
- Before grounding a recommendation in your role / preferences.

## Files & sub-folders

| File / folder | Purpose | Read when |
|---|---|---|
| `about-me.md` | Bio fact sheet — role, organization, goals, style | Always at session start |
| `conventions.md` | Writing rules — language, naming, frontmatter, wikilinks | When writing or restructuring |
| `wiki-purpose.md` | Per-topic scope charter (Goal / Scope / Thesis) | Scope decisions during ingest / query / lint |
| `projects/<slug>.md` | One per active project | When that project is referenced |
| `people/<slug>.md` | One per frequent collaborator | When that person is referenced |

You can add your own context files too (for example a positioning or voice profile if you use a
writing skill).

## projects/ rules

- One file per active project; filename `<project-slug>.md`.
- Frontmatter: `title`, `type: project`, `status`, `role`, `related-topics`.
- Update on a status change, a scope shift, or a new key person.

## people/ rules

- One file per durable collaborator (manager, peer, key client, advisor); filename `<first-name>.md`
  (or `<first>-<last>.md` to disambiguate).
- Frontmatter: `title`, `type: person`, `relation`, `organization`, `expertise`.
- Keep it professional — anything inappropriate to share with that person doesn't belong here.

## What NOT to put here

- Topical knowledge → `wiki/`.
- Conversation history → `dialogs/`.
- Articles you've read → `raw/` (then ingested to `wiki/`).
- Your own writing → `writings/`.
