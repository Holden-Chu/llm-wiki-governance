---
title: Example raw note
ingested: false
created: YYYY-MM-DD
---

# Example raw note

This is an example capture. Replace it with a real article, transcript, web clip, or
meeting note — then run `/ingest` from the vault root to compile it into the wiki.

A good raw note has: a clear claim or topic, some concrete examples or evidence, and
(ideally) a source attribution (author / url / date in the body or frontmatter).

`raw/` is immutable: the pipeline reads it but never edits the content — it only flips
the `ingested:` flag after a successful write-back.
