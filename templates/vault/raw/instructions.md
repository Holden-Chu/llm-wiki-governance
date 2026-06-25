# raw/ — External Captures (Immutable)

Original articles, transcripts, PDFs, web clippings, screenshots. **Never edit content.** The
pipeline reads from here and writes distilled source pages to `wiki/sources/`.

## Quick rule

| File type | Goes to |
|---|---|
| `.md` text (article, transcript, imported notes) | `raw/` (flat) |
| `.png` / `.jpg` / `.pdf` / `.mp3` / `.mp4` (media) | `assets/` (vault root) |

## Structure: flat, no sub-folders

`raw/` is **completely flat** — no `inbox/`, `articles/`, or `<topic>/` subdivision. `topic` and
`tags` frontmatter organize content; the AI infers content type from the file itself; the `ingested`
flag (below) removes the need for an archive folder.

## Lifecycle: state via frontmatter, not folders

Every raw file carries an `ingested` flag. Only ingest's Stage B write-back and `/tidy` may modify
the file — and only specific frontmatter fields, never the body (see Hard rules):

```yaml
---
title: ...
type: source
topic: <your-topic>
tags: [taxonomy values from wiki/tags.md]
created: YYYY-MM-DD                   # date you captured the source
source: https://...                   # original URL (canonical field — not source_url / url)
author: ...
published: YYYY-MM-DD                 # original publication date
description: "..."                    # capture-tool auto-summary (optional)
ingested: false                       # default on capture
ingested_date:                        # filled by ingest's Stage B write-back
---
```

## Hard rules

1. **Never modify content** — words and claims are verbatim, even typos. Note content issues in the
   matching `wiki/sources/` page.
   - **Carve-out — body *format* normalization (`/tidy`)**: while `ingested: false`, `/tidy` may
     normalize **format only** (whitespace, line wrapping, stray markdown-fence repair) provided
     every word, number, and claim is preserved byte-for-byte (typos included). git is the backstop:
     the diff must show **zero word changes**. Once `ingested: true`, the body is fully locked.
2. **Mutable frontmatter fields are tightly whitelisted**:
   - `ingested` / `ingested_date` — written by ingest's Stage B when the file is compiled. Once
     `ingested: true`, the file is fully locked.
   - **`/tidy` write scope** (only while `ingested: false`): `topic` (add the singular field; remove
     an empty `topics:` if present), `tags` (per `wiki/tags.md`), `type` (add `type: source` if
     missing), `ingested` (add `ingested: false` if missing); and rename a legacy `source_url:` →
     `source:`.
   - All other fields (`title`, `author`, `published`, `description`, `source`, `created`, …) are
     immutable — filled by the capture tool or you; `/tidy` must not overwrite them.
3. **Never delete** — keep originals forever.
4. **Renaming OK** to a dateless `<slug>.md` (capture date lives in frontmatter), but update the
   `wiki/sources/<slug>.md` `raw:` back-pointer.

## Capture-tool config

If you use a web clipper, point its default folder at `raw/` (flat) and use a dateless filename
template (e.g. a kebab-cased title); the capture date goes to frontmatter `created` / `published`.

## Pending backlog

The `lint` skill's backlog check flags `raw/` items with `ingested: false` older than 14 days. In
Obsidian + Dataview you can also list them:

```dataview
LIST FROM "raw" WHERE ingested = false SORT file.ctime ASC
```
