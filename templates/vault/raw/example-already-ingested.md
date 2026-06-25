---
title: "Example — an already-compiled source"
type: source
topic: <your-topic>
tags: []
created: YYYY-MM-DD
source: https://example.com/another-article
author: John Roe
published: YYYY-MM-DD
ingested: true
ingested_date: YYYY-MM-DD
---

This is an **example `raw/` capture** that has already been compiled into the wiki
(`ingested: true`). Once a note is ingested, the whole file — body and frontmatter — is locked; only
a re-distill changes anything. `/tidy` skips it, and the `lint` backlog check ignores it.

Its compiled output would live at `wiki/sources/<slug>.md`, whose `raw:` field points back here.
