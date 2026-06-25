# llm-wiki-governance

**Compile** your notes, conversations, and drafts into a curated, interlinked knowledge
wiki — where every write first passes a **cross-family critic** (a different model family
adversarially reviewing the work).

This extends Andrej Karpathy's [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)
concept with the layer he left implicit: **treat distillation as compilation, not
summarization**, and use governance to hold every page to a quality bar.

> Traditional Chinese: [README.zh-TW.md](README.zh-TW.md)

![Compile, not summarize](docs/images/en/slide-compile-not-summarize.png)

[Main features](#main-features) · [Structure](#llm-wiki--vault-structure) · [Core thesis](#core-thesis-compile-not-summarize) · [How it works](#how-it-works) · [Install](#install) · [Commands](#commands) · [Configuration](#configuration)

---

## Main features

- **Compile, not summarize** — compile sources like source code, instead of crushing them into a lossy summary (this project's core thesis)
- **5-role extraction pipeline** — Question → Reader → Comparator → Distiller → Critic, a forced division of labor
- **Cross-family adversarial critic** — review by a *different* model family, not the same model grading its own homework
- **Strict Stage A / B isolation** — analysis is read-only; only a gated Stage B writes into the wiki
- **Built-in wiki page schema** — we define four page types with their definitions, frontmatter, boundaries, and a completion hard gate (`wiki/instructions.md`) — not just empty folders
- **Extraction tiers** — fast / medium / deep, a cost ceiling chosen per source's value
- **Continuous governance** — `/lint` does more than health checks (dead links, orphans, contradictions): it does **governance** — structured debate over merge / split / restructure

---

## LLM Wiki & vault structure

Andrej Karpathy proposed the **LLM Wiki** pattern: instead of re-deriving an answer with RAG
on every query, let the LLM **continuously maintain a wiki** — as new sources arrive, it
incrementally builds and cross-links pages.

> *"Obsidian is the IDE; the LLM is the programmer; the wiki is the codebase."* — Karpathy

His gist **deliberately stops at the concept level** — he says outright that it is a pattern,
not an implementation; folder structure, schema, and page format are implementation details
outside the gist's scope. **This project turns those abstract decisions into a concrete,
runnable implementation**: the folder structure, page schema, and format below are one
ready-to-run realization of Karpathy's pattern.

**What Karpathy originally defined:**

- **Three layers**: `raw/` (immutable sources) → wiki (LLM-generated markdown) → schema (a
  config doc, e.g. `CLAUDE.md` / `AGENTS.md`, that teaches the LLM how to maintain the wiki)
- **Three operations**: `ingest` (read in a new source) / `query` (answer with citations) / `lint` (health check)
- **Two navigation files**: `index.md` (table of contents), `log.md` (chronological log)
- **Loose page types**: summary, entity, concept, comparison, overview, synthesis

**What we add / make concrete (this is the point of the project):**

| What we add | Relationship to Karpathy |
|---|---|
| A concrete, runnable folder structure + template vault | Karpathy deliberately leaves structure unspecified; we give one that runs |
| `dialogs/` and `writings/` as input sources | Karpathy has only `raw/`; we make **AI conversations** and **your own drafts** first-class sources too |
| The `/tidy` command | Karpathy has none; normalize frontmatter / tags before ingest |
| **Governance** in `/lint` (`/lint governance`) | Karpathy's lint only health-checks; we add structured debate over merge / split / restructure |
| **Built-in wiki page schema** + a per-type hard gate | Karpathy's page types are loose suggestions; we converge on 4 types with full definitions / frontmatter / boundary specs (`wiki/instructions.md`), enforced by a hard gate — not empty folders |
| `context/wiki-purpose.md` scope charter | Per-topic Goal / Key Questions / Scope / Thesis; the pipeline reads it to judge in / out of scope (like nashsu's `purpose.md`) |
| **The compile engine**: Stage A/B isolation, 5-role pipeline, cross-family critic, tiers | Karpathy has no distillation-quality mechanism; this is the core of the project (see [How it works](#how-it-works)) |
| `_governance/`, `_proposals/`, `_campaigns/` working areas | Non-wiki content that backs governance and multi-agent runs |

Below is **the knowledge vault structure this project uses** — you can adopt it as-is. **Keep
the folder names at the defaults below**: the skills and hooks currently operate on these
names (`.vault-meta.toml` reserves a `vault.folders.*` field, but full rename support is not
finished yet — do not rename folders for now).

![Vault topology](docs/images/en/slide-vault-topology.png)

```
your-vault/
├── context/            Identity layer (added; always loaded, pipeline never writes it)
│   ├── about-me.md         Who you are (role, goals, style)
│   ├── conventions.md      Writing & structure conventions (language, naming, frontmatter)
│   ├── wiki-purpose.md     Per-topic scope charter (Goal / Scope / Thesis)
│   └── instructions.md     Local map for context/
├── raw/                External captures — articles, transcripts, clippings (from Karpathy; immutable)
│   ├── example-source-note.md       Example: not yet ingested
│   ├── example-already-ingested.md  Example: already ingested
│   └── instructions.md              Local map for raw/ (immutable; ingested flow)
├── dialogs/            AI conversation archive (added — conversations are first-class sources)
│   └── instructions.md     Local map for dialogs/
├── writings/           Your own writing, drafts, specs (added — your output is a source too)
│   ├── fleeting/  specs/  articles/   three kinds of output
│   └── instructions.md     Local map for writings/
├── wiki/               AI-curated knowledge (from Karpathy; only Stage B writes here)
│   ├── sources/            "What this source said"
│   ├── concepts/           "What this concept means"
│   ├── entities/           "What this thing is" (person, tool, org)
│   ├── syntheses/          "What I conclude across sources"
│   ├── index.md            Content map (from Karpathy)
│   ├── log.md              Chronological audit trail (from Karpathy)
│   ├── tags.md             Controlled tag vocabulary
│   └── instructions.md     Write-back language & page-type rules (part of the schema)
├── _governance/        Governance candidate queue (added — pages pending merge / split / restructure)
├── _proposals/         (added | runtime-generated) per-run proposals + STATUS, deleted at run end
├── _campaigns/         (added | runtime-generated) a batch campaign's binding verdicts + wave plan
├── .vault-meta.toml    Per-vault config (the schema; shared by Claude / Codex)
├── CLAUDE.md           Claude's root entry point (the schema config doc)
├── AGENTS.md           Codex's root entry point (the AGENTS.md counterpart of CLAUDE.md)
└── ONBOARDING.md       Setup guide (copy the template, then walk through it)
```

The four `wiki/` sub-folders — sources / concepts / entities / syntheses — **borrow the type
names** from Karpathy's loosely-listed vocabulary; but **the concrete definition of each type
(what it is, what it must contain, what it must not become) is ours** — written out in full in
the shipped `wiki/instructions.md` (that spec is our own vault instructions, de-personalized
and open-sourced — itself one of the project's differentiators). Each type answers one
question and carries one completion hard gate:

- **sources/** — "who, when, said what" (a distillation of one raw source; must have anchored claims and an evidence grade)
- **concepts/** — "what this abstract idea is" (a framework / principle; must define its scope boundary)
- **entities/** — "what this concrete thing is" (person / org / tool; no source-less opinions)
- **syntheses/** — "what I conclude across sources" (must cite 2+ sources)

The hard gate blocks "category errors" at the structural level: a source page may not carry a
source-less conclusion; a concept page may not claim to be one specific person's opinion.

The schema layer is carried by three files: the root entry point `CLAUDE.md` / `AGENTS.md`
(teaches the LLM how to maintain the wiki), the page spec `wiki/instructions.md` (the four-type
definitions above), and the scope charter **`context/wiki-purpose.md`** — each topic's Goal /
Key Questions / Scope in·out / Thesis, which the pipeline reads on every run to judge whether
material is in scope (the counterpart of nashsu's `purpose.md`, but curator-only — the pipeline
never writes it).

In one line: Karpathy gave the conceptual skeleton `raw → wiki → schema` plus
`ingest` / `query` / `lint`; this project **makes it a runnable structure** and adds the two
layers Karpathy doesn't have — **compile-grade distillation** and **continuous governance**.

---

## Core thesis: Compile, not summarize

A summary is **lossy compression** — it captures the gist but drops structure, detail, and the
chain of reasoning. Run the same source through a summarizer twice and you get "the average of
an average" — what the AI research community calls **Degeneration of Thought** (Liang et al.,
2023). Most LLM-wiki implementations work exactly this way: a single LLM pass, no adversarial
review, no fidelity check — output that **looks** competent, but is a **summary, not a
compilation**.

Compilation is different — it is structured decomposition, in four moves:

- **Parse** — break the source into typed claims, each anchored back to the original text
- **Differentiate** — compare against existing knowledge; mark same / different / contradictory
- **Route** — direct material to the correct page type, with a precise execution plan
- **Verify** — adversarially review the output against the source using a **different model family**

These four steps are executed by the 5-role pipeline below (Reader = parse, Comparator =
differentiate, Distiller = route, Critic = verify; Question is the up-front anchoring). The
output preserves the source's argument structure, claims stay traceable, and contradictions are
**surfaced rather than averaged away**.

---

## How it works

### Page schema & hard gates (defined by us)

![The epistemic boundaries of the four page types](docs/images/en/slide-epistemic-matrix.png)

The repo ships a complete page spec (`wiki/instructions.md`): for each of the four types, the
**required content**, **frontmatter schema**, **page boundary** ("must not become") and
**completion criteria**. Those criteria are hard gates: a `depth: deep` page missing any
required item makes `lint` report FAIL and the pipeline's Critic refuse the write-back —
completion is judged and reported by Critic / Lint against this spec, with a mechanical layer
separately verifying the authorization artifact and frontmatter. A mechanical detector
(`lib/codename_detector.py`) additionally blocks pipeline process vocabulary (`G-*`, `Wave N`,
etc.) from being written into wiki bodies, so pages hold knowledge only, not process language.
This turns Karpathy's loose page types into an **epistemic boundary enforced before the write**.

### Stage A / Stage B isolation

![Stage A / Stage B](docs/images/en/slide-stage-ab-isolation.png)

The design invariant: **Stage A (analysis) is read-only; only a gated Stage B writes.** In the
deep tier, five agents produce proposals under `_proposals/` and debate quality among themselves
(fast stays in-conversation; governance debate lives in `_governance/`) — the analysis stage
never touches the wiki. A write happens only after one of two things: **supervised** (a human
approves each item) or **autonomous** (the tier's critic gate passes; contested items auto-defer).

This isolation is held by several layers whose **strength depends on the runtime**:
`lib/write_auth.py` generates a **short-lived JSON authorization manifest** on entering Stage B
(it records the authorized target files + a TTL, default 30 min) and verifies the target is on
the authorized list before any write; the paired hooks hard-block unauthorized writes on a
runtime that supports it (Claude PreToolUse), while other runtimes (Codex `apply_patch`) use
post-write revert as a backstop. git is the last line of defense.

### The 5-role extraction pipeline

![5-role extraction pipeline](docs/images/en/slide-extraction-pipeline.png)

Instead of one prompt that reads and writes at once, extraction is split into five roles, each
with a single job and a strict handoff contract — they are the executors of the four compile
steps above:

| Role | What it does |
|---|---|
| **Question** | Decompose "what must this page ultimately answer" (5W1H + Socratic + sufficiency check) — anchor before reading |
| **Reader** (parse) | Produce an anchored claim list, each tagged with evidence type and pointing back to the source |
| **Comparator** (differentiate) | Compare against the existing wiki: same / different / additional / contradiction / boundary |
| **Distiller** (route) | Route material (new page / update / merge / split / ignore) and draft, with an execution plan |
| **Critic** (verify) | Adversarially review against 15 reject conditions, defaulting to "this page should not pass" |

### Cross-family adversarial review

![Cross-family critic](docs/images/en/slide-cross-family-critic.png)

Most "AI reviews its own work" is the same model criticizing itself. This pipeline hands review
to a **different model family** — independence comes from the family difference, not from
re-prompting the same weights. In the deep tier: the drafting side (a same-family Critic) reviews
first → a cross-family Critic (`codex` / `gemini` / `claude` analyzer) independently reviews the
same output → a moderator reconciles the two verdicts, with one iron rule: **never average away
a fatal finding** (the stricter side wins). When no cross-family critic is available, behavior is
configurable (`downgrade` default / `block` for strict); autonomous deep additionally has
`tiers.autonomous_deep.all_cross_family_unavailable` (downgrade to medium when all three families
are unavailable).

### Extraction tiers

![Extraction tiers](docs/images/en/slide-extraction-tiers.png)

You choose the distillation depth (a cost ceiling), defaulting to `deep`:

| Tier | Pipeline | Critic | When to use |
|---|---|---|---|
| **fast** | single pass | none | simple notes, low-risk clippings |
| **medium** | full 5 roles | one same-family critic | ordinary articles, medium complexity |
| **deep** | full 5 roles | cross-family critic + moderator | high-value sources, fidelity required |

**One-way ratchet**: a tier can only go up, never down. The frontmatter `depth` field encodes
both the distillation depth and "the strength of the gate that verified it" — `depth: shallow`
is a re-distill candidate; `depth: deep` has passed the full adversarial gate.

### Continuous governance

![Continuous governance](docs/images/en/slide-continuous-governance.png)

The pipeline does not end at ingest. `/lint` continuously health-checks the wiki and surfaces
structural problems: dead links, orphan pages, notes sitting in `raw/` un-distilled for over 14
days, cross-page contradictions, and candidates that should be merged / split / restructured
(filed into `_governance/`). `/lint governance` works the governance queue: triage → structured
debate (using the same 5-role pipeline) → link-network rewrite. Detection and resolution close
the loop inside one skill — the governance layer Karpathy's lint does not have.

---

## Install

> Requires Python 3.11+ (the config loader uses the stdlib `tomllib`).

**First build the vault structure, then install the pipeline** (the write-gate hooks are optional).
The plugin ships skills / agents only and **does not include the wiki structure** — that comes from
`templates/vault/`.

### Step 1: Build your vault structure

1. Copy the `templates/vault/` skeleton to wherever you want your knowledge base (an Obsidian vault, a plain folder, or a git repo all work).
2. Copy the config: `.vault-meta.example.toml` → `.vault-meta.toml`, and edit `user.display_name`,
   `language.writeback_label`, `vault.marker`.
3. **Align the marker**: the first heading of your vault-root `CLAUDE.md` (or `AGENTS.md`) must
   equal the `vault.marker` in your config (the skill preflight checks this and aborts on mismatch).
4. Define your topic vocabulary in the Active topics of `wiki/instructions.md`.

> Already have a Karpathy-style vault? Just add the config file, the `dialogs / writings / _governance`
> folders, and the marker — no need to rebuild.

### Step 2: Install the pipeline

This project is tool-neutral: it ships role agents in both Claude (`agents/claude/*.md`) and Codex
(`agents/codex/*.toml`) formats. Pick the path that fits your runtime.

**Claude Code — install from the marketplace (recommended)**

Paste these two lines into Claude Code:

```
/plugin marketplace add <owner>/llm-wiki-governance
/plugin install llm-wiki-governance@llm-wiki-governance
```

The first line **registers** this repo as a plugin marketplace (reading `.claude-plugin/marketplace.json`);
the second actually **installs** it. After installing, the skills (`ingest` / `query` / `lint` / `tidy`)
and the 8 role agents load automatically. Replace `<owner>` with this repo's GitHub path (`owner/repo`).

> Installed as a plugin, the commands carry the plugin namespace, e.g. **`/llm-wiki-governance:ingest`**.

**Claude Code — local mount (testing / not publishing)**

Clone and mount directly:

```
claude --plugin-dir /path/to/llm-wiki-governance
```

Or copy `skills/*` into `~/.claude/skills/` and `agents/claude/*` into `~/.claude/agents/` — with
this install the commands are **bare**: `/ingest`, `/query`… (no namespace).

**Codex and other runtimes**

Clone the repo and point your runtime at `skills/` and `agents/codex/` (Codex has no `/plugin`
marketplace like Claude's; mount by directory instead).

### Step 3: Install the write-gate hooks (recommended)

Run `hooks/install.sh <your-vault-path>`: it installs the git **pre-commit** hook into your vault
and **prints** the PreToolUse / PostToolUse / SessionStart / Stop config for you to paste into your
runtime config (Claude `settings.json` / Codex `config.toml`). **Without hooks, Stage A/B isolation
and write authorization stay at the agent-convention level only**; with hooks you get mechanical
enforcement (Claude hard-blocks unauthorized writes; Codex post-write revert + a pre-commit
backstop). See `hooks/README.md` for details.

### Step 4: Try it

From the vault root, run `/ingest` on the example note in `raw/`, then `/query` it something. See
`templates/vault/ONBOARDING.md` for the full setup walkthrough.

---

## Commands

Typical flow: drop material into `raw/` → `/ingest` to compile it into a wiki page → `/query` to
ask → `/lint` periodically to health-check. Run everything from the **vault root**.

| You type | What the pipeline does |
|---|---|
| `/ingest` | Compile one `raw/` / `dialogs/` / `writings/` source into a wiki page (default deep: 5 roles + cross-family critic) |
| `/ingest fast` | Single shallow pass, for simple, low-risk notes |
| `/query <question>` | Answer from the wiki with citations; to save a new page it first gives a triage suggestion and, **with your approval**, writes via `query-crystallize` |
| `/lint` | Health-check the wiki: dead links, orphans, contradictions, stale raw, missing concepts |
| `/lint governance` | Work the governance queue: triage → structured debate → link-network rewrite |
| `/tidy` | Tidy notes before ingest: normalize frontmatter, tag vocabulary, and body format (taxonomy changes are proposal-based and append to `log.md`) |

> Distillation depth (fast / medium / deep) and single / batch / campaign scope are chosen at
> `/ingest` kickoff, not as separate commands. Installed as a plugin, prefix commands with the
> namespace (`/llm-wiki-governance:ingest`).

---

## Configuration

Every per-deployment value lives in one tool-neutral **`.vault-meta.toml`** (Claude and Codex read
the same file via `lib/vault_meta.py`; no adapter needed). Copy the `.example` and edit:

| Key | Purpose |
|---|---|
| `user.display_name` | Your name (metadata) |
| `language.writeback_label` | The language pages / reports are written in |
| `vault.marker` | The heading your root `CLAUDE.md` / `AGENTS.md` carries |
| `vault.folders.*` | Vault folder names (**reserved field**; currently fixed to the defaults — do not rename) |
| `tiers.default` | `fast` \| `medium` \| `deep` — the default distillation depth |
| `review_mode.default` | `supervised` (human approves each item) \| `autonomous` (critic-gated) |
| `critic.gate.cross_family_unavailable` | `downgrade` (default) or `block` |
| `critic.gate.cross_families` | The model families used for the cross-check (e.g. `["codex", "gemini"]`) |
| `tiers.autonomous_deep.all_cross_family_unavailable` | What to do in autonomous deep when all three critic families are unavailable (e.g. `downgrade_to_medium`) |

**Critic posture**: most people won't have all three analyzer CLIs installed, so the default is
`downgrade` (drop one tier when a cross-family critic is missing). To require a cross-family pass
before any write, set `block`.

**Canonical mode (optional)**: place an empty `.llm-wiki-managed` file next to `.vault-meta.toml`
and a missing / invalid config will **fail loud** instead of silently applying defaults.

---

## What's not included

- **It does not rebuild the basic LLM Wiki skeleton.** "raw → wiki, ingest / query / lint" is
  Karpathy's pattern and the community already has many implementations; this project does not
  redo that layer — it only ships a minimal, runnable template vault (`templates/vault/`) for you
  to plug into.
- **It does not include your personal topic taxonomy** (topic vocabulary) or any specific
  deployment-environment integration — those are yours to define.

---

## License

MIT — see [LICENSE](LICENSE). You're free to use, modify, and distribute (including commercially);
the only condition is preserving the copyright notice, and the author carries no warranty liability.
