---
type: charter
updated: YYYY-MM-DD
---

# Wiki Purpose — per-topic scope charter

> **What this file is.** A per-topic *intent charter*. For each active topic you declare its
> **Goal / Key Questions / Scope (in & out) / Thesis**. The pipeline reads this file on every
> run to decide whether incoming material is in scope — out-of-scope material routes to
> `source-only`, `defer`, or another topic instead of spawning a page here.
>
> **Curator-manual-only.** This file is the scope standard itself, so the pipeline *reads* it
> but never *writes* it (a wiki may not rewrite its own charter). You edit it by hand; at most
> the pipeline proposes a draft block after a run for you to approve.
>
> Inspired by the `purpose.md` pattern in community LLM-wiki implementations (e.g.
> [nashsu/llm_wiki](https://github.com/nashsu/llm_wiki)).
>
> **You can start empty.** With no block for a topic, the pipeline simply has no scope signal
> for it and falls back to looser routing. Add a block per topic as the topic matures. Keep the
> topic slugs in sync with `wiki/instructions.md` § Active topics.

<!-- Duplicate the block below for each active topic. Delete this placeholder example. -->

## <topic-slug>

- **Goal** — what this topic is for; why you keep it.
- **Key Questions** — the questions pages under this topic should answer.
- **Scope — in** — what belongs under this topic.
- **Scope — out** — what does NOT belong, and where it should go instead.
- **Thesis** — your current through-line / point of view on this topic. *(optional)*
