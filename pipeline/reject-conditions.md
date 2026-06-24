# Reject conditions (the gate) — extracted from distillation-pipeline.md (WS3 split)

> Section number §5 preserved as stable anchor; cross-references (§N.M) unchanged — locate files via the Section Map in distillation-pipeline.md.

## 5. Reject conditions — the gate (Critic enforces)

The gate checks whether ingredients are *doing work*, not just present. Any "fail / unsure on a material point" → reject for rewrite. Stay calibrated: prefer one decisive rejection over a pile of nitpicks; do not block on cosmetic issues.

**(a) Type-boundary checks**
1. **Right type?** Source isn't drawing conclusions; concept isn't a single-source TL;DR; synthesis has new framing; entity isn't an abstract concept. (§3 + `wiki/instructions.md`)
2. **No cross-type bleed?** Curator inference is marked as inference and lives in the right section, not blended into source claims.
3. **Synthesis is real?** Compares ≥2 distinct inputs and yields a new framing. Single-input "synthesis" → downgrade to a concept update or label as an open question, do not create.

**(b) Evidence & use checks**
4. **Argument reconstructed, not scattered?** The source's central thesis, mechanism, and implications are captured — not just a flat list of claims. *(primary guard against summaries)*
5. **Claims traceable?** Every *important* claim cites an exact source claim. Major source claims, tensions, and caveats are not silently dropped (no cherry-picking).
6. **Evidence does work?** Each example/quote is mapped to a specific claim/mechanism/boundary/conflict — no decorative quotes. **If the source supplied an example and the draft dropped it → under-distilled → reject. If the source genuinely had no example, do not demand one** — record a confidence/limitation note instead (not a draft defect).
7. **Abstraction is reusable?** A concept's abstraction can be stated as a rule/mechanism/decision-criterion; vague abstractions ("AI improves productivity") → reject.
8. **Differentiated for real?** The page states a boundary that **changes a decision** — placement, merge-vs-keep-separate, applies/does-not-apply scope, or reader action — not "related but different". And the adjacent pages chosen for comparison are the right ones.
9. **"Most likely wrong" stated?** The page has an explicit line on where it is most likely wrong / what evidence is missing / under what conditions it does not hold. *(from "refute first, then write")*
10. **So-what present?** The page states its actionable implication / why it matters for the user's work or decisions. *(the fourth sentence type)*
11. **Linked, not orphan?** The page cross-links into the knowledge graph (wikilinks to related pages), so it is part of the network, not isolated.
12. **Secondary-summary disclosed?** If the source is itself a summary of other work, that limitation is stated.
13. **Calibrated?** Contested / single-source / low-confidence claims are marked (`confidence` / `contested` / open questions), not written as hard fact.
14. **Scope/granularity sane?** The page names one stable knowledge object and one reason it belongs at that granularity (not too broad, narrow, or multi-concept).
14b. **Title self-describing & navigable? (A2.4 — minimal Stage-1 title convention)** The title states the knowledge object in domain terms — concept = the concept noun; source = author + topic; synthesis = the question it answers — **never a codename / process token** (enforced by the A3 detector, §5.15) and not a vague label. A reader scanning `index.md` or the graph can tell what the page is from the title alone. *(Full title/graph conventions are Part B / #8.)*

**(c) Wiki-native prose check**
15. **Wiki-native prose?** The body states *knowledge*, not *pipeline process*. Reject if the canonical body carries distillation/campaign/governance process language — round numbers, candidate/cluster/claim IDs (`C*`/`G-*`/`D*`/`R*`/`GAP-*`/`QS-*`/`QB*`), route rationale, "this run / this round / Wave N", curator-decision narrative, or "why this was linked/attributed here". That language belongs in `log.md` and the proposal file, never in a wiki page. **Enforcement is the shared mechanical detector `${CLAUDE_PLUGIN_ROOT}/lib/codename_detector.py`, not a hand-read list** — a literal critic passed the original R-ID leak precisely because `R*` was absent from the enumeration. It is tiered: HARD tokens (`G-*`/`GAP-*`/`QS-*`/`QB*`/Wave N/this round/round numbers) reject; ambiguous `R*`/`C*`/`D*` are advisory (they also occur in legit prose — vitamin D3). The §8 contract "`body_ops` is literal prose, never an R-ID summary" is enforced through this same gate (any family). The identical detector also runs at Stage B pre-write, lint 13f, and the vault pre-commit backstop. **Exception (not a false positive):** a page whose *subject* genuinely is the pipeline/governance itself may name those terms as knowledge — the test is "would a reader querying this topic need this sentence?" (knowledge, keep) vs "does it only explain how THIS run made a choice?" (process, reject). *(The underlying defect: proposal-voice prose leaking into canonical bodies.)*

   **Source-page sub-pattern (R13 sharpen — a source-page gap case).** The trap hides in a `source` page's (or any page carrying a source's) **Limitations / Open-questions / cross-refs**, where the line *looks* like knowledge. The sharp test is **vocabulary**: state a gap or boundary in **domain terms** (the knowledge — "does not cover X", "the boundary against Y is Z") = keep; the moment it turns into **pipeline terms** it is process voice → reject and relocate:
   - "does **not yet update** [[page]]" / "**should live in** [[page]]" / "pending a synthesis once more sources arrive" → the page's maturity belongs in frontmatter (`confidence` / `evidence_class`) + `log.md`, not the body.
   - "X is a **curator inference**, don't attribute it to the author" → that is a Stage-A provenance note for the proposal, not a sentence a reader of this topic needs.
   - **Cross-reference direction:** a cross-ref may only point **forward as knowledge** — "see [[X]] for <topic>". It may **not** carry a routing/governance judgment — "that **belongs in** [[X]]", "currently under governance review", "superseded pending merge".

   **Remediation is class-level (R13 sweep).** When §5.15 fires it is a **class finding**, never a one-sentence fix: the Distiller sweeps **every** section of the page for the same pattern in a single pass (Limitations, Open-questions, cross-refs, …). Per-sentence scraping leaves a sibling process-voice line surfacing on each round.

### Blocking vs advisory

Not every condition blocks a write, and suggestions never **sum** into a reject (no count-based escalation — one blocking fail is enough).

- **Blocking** (fail → page cannot pass): §5.1, §5.3, §5.4, §5.5, §5.6 *(only when the source had an example)*, §5.7, §5.8, §5.15.
- **Advisory by default** (fail → suggestion): §5.9, §5.11, §5.13, §5.14.
- **Conditional:** §5.10 (so-what) is **blocking for `source` / `synthesis`**, advisory for `entity`; §5.12 (secondary-summary) is **blocking when misattribution would result**, else advisory.

---

