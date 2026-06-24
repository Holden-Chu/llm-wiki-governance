# llm-wiki-governance

A multi-agent **knowledge-distillation pipeline** that turns your raw notes, saved
conversations, and drafts into a **curated, interlinked wiki** — governed by an
independent **cross-family critic** where different model families adversarially
review each other before anything is written.

> **Status: early access.** De-personalized open-source export of a
> production-grade knowledge pipeline. Some surfaces (plugin packaging, CI,
> enforcement hooks) are still being finalized — see [Roadmap](#roadmap).

---

## Starting from Karpathy's LLM Wiki

In April 2026, [Andrej Karpathy published a gist](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)
that proposed a simple but powerful idea: instead of using RAG to re-derive
answers every query, let the LLM **maintain a persistent wiki** — incrementally
building and cross-linking pages as new sources come in.

> *"Obsidian is the IDE; the LLM is the programmer; the wiki is the codebase."*
> — Karpathy

The gist defined three operations (`ingest`, `query`, `lint`), a flat
`raw/ → wiki/` folder layout, and a set of page types. Within weeks, **12+
independent implementations** appeared on GitHub — from nashsu's graph-based
approach (10k+ stars) to synthadoc's cron-driven automation and link's
freshness state machine.

**The shared weakness:** almost all of them run a single LLM pass (or a
two-step chain-of-thought). The model reads your source, writes a wiki page,
and moves on. There is no adversarial review, no separation between analysis
and writing, and no formal check that the output is faithful to the source.
The result often looks competent — but it's a **summary, not a compilation**.

### Compile, not summarize

This is the core thesis of this project, and where it diverges from most
LLM Wiki implementations:

![Compile, not summarize](docs/images/slide-compile-not-summarize.png)

A summary is lossy compression — it captures the gist but discards structure,
nuance, and the reasoning chain. Run the same source through a summarizer
twice, and you get the "average of an average" — what the AI research community
calls **Degeneration of Thought** (Liang et al., 2023).

A compilation is structured decomposition. Like a real compiler, it:

1. **Parses** the source into typed claims (the Reader anchors every claim to a
   source line)
2. **Differentiates** against existing knowledge (the Comparator maps what's
   same / different / contradictory)
3. **Routes** material to the correct page type with a precise execution plan
   (the Distiller)
4. **Adversarially verifies** the output against the source (the Critic — from
   a *different model family*)

The output preserves the argument structure of the original. Claims stay
anchored to their source. Contradictions are surfaced, not averaged away.

---

## Vault Topology

The knowledge vault has a strict data-isolation topology. Raw inputs flow
inward; only governed Stage B writes touch the curated wiki.

![Vault Topology](docs/images/slide-vault-topology.png)

```
your-vault/
├── context/            # Identity — about you, your projects, conventions
│   └── about-me.md
├── raw/                # External captures — articles, transcripts, clips
│   └── example-note.md     (IMMUTABLE — pipeline reads, never edits content)
├── dialogs/            # Saved AI conversations — discussions worth keeping
├── writings/           # Your own writing — flash thoughts, drafts, specs
├── wiki/               # AI-curated knowledge (the compiled output)
│   ├── sources/        #   "What did this source say" (1:1 with a raw/ item)
│   ├── concepts/       #   "What does this idea mean" (reusable frameworks)
│   ├── entities/       #   "What is this thing" (people, tools, orgs)
│   ├── syntheses/      #   "What do I conclude" (cross-source arguments)
│   ├── index.md        #   Content map — AI's first read on any query
│   ├── log.md          #   Mechanical audit trail
│   └── tags.md         #   Controlled tag vocabulary
├── _governance/        # Governance candidate queue (not wiki content)
├── .vault-meta.toml    # Per-vault configuration (one file, tool-neutral)
└── CLAUDE.md           # Root entry point for AI sessions
```

| Folder | Role | Who writes | Isolation rule |
|---|---|---|---|
| `raw/` | External captures (articles, transcripts, clips) | You (via web clipper, manual) | **Immutable** — pipeline only flips the `ingested:` flag |
| `dialogs/` | Saved AI conversations | You / AI (with permission) | Read by `/ingest` as source material |
| `writings/` | Your own writing, drafts, specs | You | Read by `/ingest` as source material |
| `wiki/` | Curated knowledge graph | **Stage B only** (gated writes) | AI-owned; governed by page-type rules |
| `context/` | Identity layer (about you, conventions) | You | Always loaded, never pipeline-written |
| `_governance/` | Candidates for merge / split / restructure | `/lint` or Comparator files them | Consumed by `/lint governance` |

### The Four Page Types (Epistemic Matrix)

Not all knowledge is the same kind. The wiki enforces four distinct page types,
each with its own hard gates:

![Epistemic Matrix](docs/images/slide-epistemic-matrix.png)

| Type | Answers | One page = | Hard gate |
|---|---|---|---|
| **sources/** | "Who said what, when" | One raw source's distillation | Must have anchored claims with evidence class |
| **concepts/** | "What does this abstract idea mean" | One concept, framework, or principle | Must define scope boundary; requires TL;DR |
| **entities/** | "What is this specific thing" | One person / org / tool / product | Must have atomic facts; no opinion without source |
| **syntheses/** | "What do I conclude across sources" | One cross-source argument or decision | Must cite 2+ sources; state decision rationale |

This isn't arbitrary taxonomy — it's an **epistemic boundary**. A source page
can never carry unsourced conclusions. A concept page can never claim to be
a specific person's opinion. The type system prevents category errors at the
structural level.

---

## The Iron Rule: Stage A / Stage B Isolation

This is the non-negotiable design invariant:

![Stage A / Stage B](docs/images/slide-stage-ab-isolation.png)

**Stage A (analysis) is read-only. Only the gated Stage B writes.**

Five AI agents analyze your source, produce proposals under `_proposals/`, and
debate quality — but none of them can touch your wiki. Writes happen only after:

- **Supervised mode:** a human reviews and approves each item, or
- **Autonomous mode:** the tier's critic gate passes (cross-family for deep),
  contested items are auto-deferred, and git revert is the backstop.

The write-auth mechanism (`lib/write_auth.py`) generates a cryptographic
manifest at Stage B entry and validates it before each file write. No analysis
process can directly contaminate the curated knowledge base.

---

## The Extraction Engine: 5-Role Multi-Agent Pipeline

Instead of one prompt that reads and writes, the pipeline decomposes extraction
into five specialized roles with strict handoff contracts:

![Extraction Pipeline](docs/images/slide-extraction-pipeline.png)

| Role | What it does | Why it's separate |
|---|---|---|
| **Question** | Decomposes what the resulting page must answer (5W1H + Socratic questions + sufficiency verdict) | Frames the extraction *before* reading — prevents confirmation bias |
| **Reader** | Produces an anchored claim inventory with typed evidence (direct / inferred / author-opinion), each claim tagged with an R-ID back to the source | Forensic reading, not summarization — every claim traceable |
| **Comparator** | Maps new material against existing wiki pages: same / different / additional / contradiction / boundary | Finds what *changes a decision*, not just what's new |
| **Distiller** | Routes material (new page / update / merge / split / ignore) and drafts the output with a precise execution plan | Routing precision — won't create a page when an update suffices |
| **Critic** | Adversarially reviews the draft against 15 reject conditions, assuming the page should NOT pass | Assumes failure — tries to break the output before it's written |

> **"Reject one-shot generation. Force decomposition through division of labor —
> anchoring, differentiation, and adversarial verification."**

---

## The Cross-Family Critic (the headline)

Most "AI reviews its own work" setups ask one model to critique itself. This
pipeline runs the critique on a **different model family** — the independence
comes from the family difference, not from re-prompting the same weights.

![Cross-Family Critic](docs/images/slide-cross-family-critic.png)

The deep tier's adversarial review works like this:

1. **The Drafter** (same-family Critic) reviews first — catches structural
   and rule-compliance issues
2. **The Cross-Family Critic** (a different model family: `codex` / `gemini` /
   `claude` analyzers) independently reviews the same output — catches
   blind-spot issues the same family misses
3. **The Moderator** reconciles both verdicts — but with a hard rule:
   **never average away a critical finding**. If the critics disagree on a
   blocking issue, the stricter verdict wins.

This prevents **Degeneration of Thought** — the phenomenon where a model
reviewing its own output converges toward plausible-sounding but unfaithful
text. In practice, cross-family critics consistently catch issues that
same-family review misses (over-claims, misattributions, subtle boundary
violations).

When a cross-family critic isn't available, behavior is configurable:

| `critic.gate.cross_family_unavailable` | Behavior |
|---|---|
| `downgrade` (default) | Falls back to a lighter tier (deep → medium) |
| `block` | Strict — refuses to write without cross-family review |

---

## Extraction Tiers

Pick how deep to distill — a cost ceiling you confirm at the start of every
run:

![Extraction Tiers](docs/images/slide-extraction-tiers.png)

| Tier | Pipeline | Critic | Use when |
|---|---|---|---|
| **fast** | Single-pass | None | Simple notes, low-stakes captures |
| **medium** | Full 5-role | One same-family critic | Standard articles, moderate complexity |
| **deep** | Full 5-role | Cross-family critic + moderator | High-value sources, must be faithful |

**The ratchet:** tiers only upgrade, never downgrade. A `depth: shallow` page
is a re-distill candidate; a `depth: deep` page has passed the full
adversarial gate. The `depth` field in frontmatter encodes both the distillation
level and the gate strength that validated it.

---

## Continuous Governance (`/lint`)

The pipeline doesn't stop after ingest. `/lint` continuously health-checks
the wiki and surfaces structural problems:

![Continuous Governance](docs/images/slide-continuous-governance.png)

- **Dead links** — wikilinks pointing to pages that no longer exist
- **Orphan pages** — wiki pages with no inbound links
- **Stale raw items** — `raw/` notes pending compilation for >14 days
- **Contradictions** — conflicting claims across pages
- **Governance candidates** — pages that should be merged, split, or
  restructured, filed into `_governance/` for structured debate

`/lint governance` consumes the governance queue: triage → structured debate
(using the same 5-role pipeline) → link-network rewrite. Detect and resolve
in one skill.

---

## Project Structure

```
llm-wiki-governance/
├── pipeline/               # Methodology specs
│   ├── distillation-pipeline.md    # Core pipeline spec
│   ├── stage-boundary.md           # Stage A/B isolation rules
│   ├── tiers.md                    # fast / medium / deep definitions
│   ├── reject-conditions.md        # 15 reject conditions for the Critic
│   ├── handoff-contract.md         # Inter-role data contracts
│   ├── mode-governance.md          # Governance debate protocol
│   ├── orchestrator.md             # Orchestration flow
│   └── decisions-log.md            # Design decisions + rationale
├── agents/                 # Role agent definitions
│   ├── claude/             #   Claude Code format (.md)
│   └── codex/              #   OpenAI Codex format (.toml)
├── skills/                 # User-facing commands
│   ├── ingest/             #   /ingest — the extraction pipeline
│   ├── lint/               #   /lint — health checks + governance
│   ├── query/              #   /query — answer from the wiki
│   └── tidy/               #   /tidy — frontmatter normalization
├── lib/                    # Shared Python modules
│   ├── vault_meta.py       #   Config loader (.vault-meta.toml)
│   ├── write_auth.py       #   Write authorization manifest
│   └── codename_detector.py
├── hooks/                  # Git/runtime hooks for write safety
├── scripts/                # CI + audit scripts
├── templates/vault/        # Starter vault skeleton
├── docs/                   # Additional documentation
└── tests/
```

---

## Install

> Requires Python 3.11+ (the config loader uses stdlib `tomllib`).

1. **Install as a Claude Code plugin** (`/plugin`), or clone and point your
   runtime at `skills/` and `agents/`.
2. **Copy the vault template**: `templates/vault/` → your vault root.
3. **Copy and edit config**: `.vault-meta.example.toml` → `.vault-meta.toml`
   in your vault root. See [Configuration](#configuration).
4. **Try it**: run `/ingest` from your vault root on a note in `raw/`.

See `templates/vault/ONBOARDING.md` for the full setup guide.

## Configuration

All per-deployment values live in one tool-neutral **`.vault-meta.toml`** (Claude
and Codex read the same file via `lib/vault_meta.py`; no adapter needed). Copy
the `.example` and edit:

| Key | What |
|---|---|
| `user.display_name` | Your name (metadata) |
| `language.writeback_label` | The language pages / reports are written in |
| `vault.marker` | The heading your root `CLAUDE.md` / `AGENTS.md` carries |
| `vault.folders.*` | Your vault's folder names |
| `critic.gate.cross_family_unavailable` | `downgrade` (default) or `block` |
| `tiers.default` | `fast` \| `medium` \| `deep` — the pre-filled suggestion at kickoff (every run still asks) |

## What's Not Included

This export is the **pipeline subset** only:

- **Personal taxonomies** — your topic vocabulary is yours to define
  (see `wiki/instructions.md`)
- **Deployment integrations** — external integration bridges, runtime-specific
  hooks wiring, and scheduling are excluded (the pipeline is
  tool-neutral by design)
- **Governance history** — decision rationale is included; iteration-specific
  provenance notes are generalized

## Roadmap

- [x] Template vault skeleton + onboarding
- [x] CI — de-personalization guard + lib self-test + config / manifest parse
- [ ] Pluggable critic-adapter documentation
- [ ] Claude / Codex parity checker
- [ ] Enforcement hooks setup guide (write-guard / pre-commit)
- [ ] Full clean-machine end-to-end test
- [ ] Detailed per-role agent documentation

## License

MIT — see [LICENSE](LICENSE).
