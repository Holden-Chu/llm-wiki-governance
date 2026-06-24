# Stage A / Stage B boundary — extracted from distillation-pipeline.md (WS3 split)

> Section number §2 preserved as stable anchor; cross-references (§N.M) unchanged — locate files via the Section Map in distillation-pipeline.md.

## 2. The Stage A / Stage B boundary (the iron rule)

Two stages with different write permissions:

- **Stage A — Analysis.** Roles 1–5. Reads the source note + existing `wiki/`. Produces a **distillation proposal** (§6). It **writes nothing to the canonical wiki** — no `wiki/` pages, no `index.md`, no `log.md`, never flips `ingested:`. Any proposal artifact it persists lives **outside `wiki/`** and is treated as a transient build artifact, not knowledge (§6).
- **Stage B — Governance (the only writer).** The **Curator** (the user) reviews the proposal, approves **per item** (no blanket "approve everything"), and only then does **ingest's own gated write-back** run — per the **Stage B write-back contract** (§9). It does not reuse a legacy single-pass compile.

This preserves the property: **thinking happens in review; archiving is its result.**

### Stage B has two modes — `review_mode`, chosen once per run at kickoff (R15)

Stage A is **identical** in both modes (read-only, proposal-only — conflict rule 4 below holds unconditionally). Only **Stage B's gate** differs:

- **`supervised`** (default) — Stage B exactly as above: the Curator approves **per item**, then the write-back runs.
- **`autonomous`** (review-off) — **interactive only** (the user is present and switched it on for this run); this is **not** scheduling/cron, which stays manual-only (the §6 automation note is unchanged). The Curator does not approve per item; the **tier's critic gate is the gatekeeper**:
  - items that **pass** the gate (and whose route is clean) are **auto-written per the recommendation**;
  - any **contested** item (a critic reject, a cross-family DISAGREE, an unresolved conflict) is **auto-deferred** to the backlog (`_governance/`, `kind: redistill` for single-page quality);
  - a **run-end close-out report** lists what was written, what was deferred (page · reason · kind), the tier used, and any weak-gate (`medium`) flag. The backstop is that report + **git revert**.
  - **No inline human block (invariant — F-A10):** an autonomous run never stops to ask. Every blocking source maps to an **auto-resolution** (the §7 DISAGREE→defer rule, the R19 B2 auto-fix, a repair round, or a conservative default) or an **auto-defer**. The human's role moves entirely to *after* the run: clear the backlog, inspect diffs.
  - **Write-authorization timing (F-A1b):** the §3 `.write-auth.json` is generated **after the critic gate passes and before the auto-write** (replacing "after the human gate"). The event is **`distill-stageb`** for **extraction** runs (enum unchanged); an autonomous **`/lint governance`** write uses **`governance-stageb`** (§11.7) — same timing, different sanctioned event.
  - **Tier legitimacy (F-A7, accepted-risk posture on record):** autonomous runs at whatever tier the Curator selected. **`autonomous`+`medium` is allowed** (gate = one same-family critic + close-out report + git revert); **`autonomous`+`fast`** (no critic) auto-writes only mechanical / whitelist items and **defers the rest**. Autonomous does **not** force `deep`.

### The conflict rules (how Stage A/B avoids corrupting the vault)

1. **Only Stage B writes the canonical wiki.** Stage A only emits a proposal. No racing writers.
2. **`ingested: true` flips only at write-back**, and only after the page writes for that source succeed. A background/scheduled run that produced a proposal must NOT mark the source ingested. (A **re-distill** of an already-ingested source does not touch the flag at all — the wiki page's `depth: shallow|deep` is the depth signal; fast tier = shallow, deep tier = deep. a legacy single-pass compile also wrote shallow.)
3. **`index.md` / `log.md` are touched only by the Stage B write-back**, serialized.
4. **All page creations AND updates are proposed, never applied by Stage A** — this covers *new* `concept`/`entity`/`synthesis` pages **and edits to existing pages**. Stage A emits deltas; the human approves each; the wrapper applies them. "Continue / do them all" authorizes *processing more sources*, never *applying writes*.
5. **Per-page approval + audit trail.** Stage B approval is per page, not blanket. Every applied write logs to `log.md` what was approved and written — so even when a transient proposal file is deleted, the audit trail survives. (In `autonomous` mode the per-page *human* approval is replaced by the tier's critic gate + auto-defer of contested items + the close-out report, §2; the `log.md` audit trail is identical, and additionally records the `review_mode` + tier.)
6. **Concurrent proposals targeting the same page must be reconciled before write-back** (batch V2): if two proposals edit the same `concept`, the Curator sees them together; the wrapper does not blind-apply both.

---

