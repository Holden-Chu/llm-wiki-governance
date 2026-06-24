#!/usr/bin/env python3
"""Shared codename detector — Part 1.7 A3 (single source of truth).

Mechanical detector for pipeline process-language tokens leaked into wiki page
bodies (the §5.15 / lint-13f boundary). One implementation, four mounts:
  - vault-pre-commit.sh  (runtime-agnostic HARD backstop — blocks on `hard`)
  - lint 13f             (corpus scan — reports hard + advisory)
  - ingest Stage B       (pre-write scan, all tiers incl fast — run before write-back)
  - critic §5.15 gate    (medium/deep — same detector, not a hand-read enumeration)

Tiered: replacing an enumeration that a single same-family
critic could read literally and pass (the medium R-ID leak). Two tiers:
  HARD     — unambiguous process tokens; effectively never legit knowledge prose.
             pre-commit blocks on these.
  ADVISORY — R\\d / C\\d / D\\d / Q0: real process IDs but ALSO legit content
             (vitamin D3, C4, R2-D2). Flagged for human/agent confirm; never
             auto-blocks a commit.

`pipeline_subject: true` (set only at Stage B, frontmatter-only) downgrades every
finding to an allowed flag — a page whose subject *is* the pipeline may name these
as knowledge, but they stay visible to the reviewer (allowed, never silent).

CLI:
  codename_detector.py <file.md> [...]   # exit 1 if any HARD finding (for hooks)
  codename_detector.py --stdin           # read one body from stdin
  codename_detector.py --all <file.md>   # also list advisory findings
"""
import re
import sys

# --- Unambiguous process tokens — safe to HARD-block -------------------------
HARD_PATTERNS = [
    (r"\bG-\d{4}-\d{2}-\d{2}(?:-\d+)?\b", "governance candidate ID (G-*)"),
    (r"\bGAP-[A-Z]+\d*\b", "gap marker (GAP-*)"),
    (r"\bQS-(?:orient|chal|synth)-\d+", "staged question ID (QS-*)"),
    (r"\bQB\d\b", "question-baseline ID (QB*)"),
    (r"\bWave\s*\d", "wave label"),
    (r"this round", "process voice (this round)"),
    (r"\bthis run\b", "process voice (this run)"),
]
# --- Ambiguous digit tokens — also legit prose → ADVISORY only ----------------
# ("round N" demoted from HARD — legit in business/finance prose like "funding round 3";
#  pipeline-round leaks still surface as advisory.)
ADVISORY_PATTERNS = [
    (r"\bR\d+\b", "possible Reader claim-ID (R*)"),
    (r"\bC\d+\b", "possible cluster-ID (C*)"),
    (r"\bD\d+\b", "possible draft-ID (D*)"),
    (r"\bQ0\b", "possible question-zero (Q0)"),
    (r"\bround\s+\d+\b", "possible round number (process voice only if pipeline)"),
]
# --- Legal claim-type markers — never a finding ------------------------------
WHITELIST = [
    "(direct claim)", "(author opinion)", "(metric)", "(example)",
    "(curator inference)", "(inference)", "(folk-knowledge)",
]


def _split_frontmatter(text):
    """Return (frontmatter_text, body_text). Frontmatter is the leading --- fence."""
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            return text[3:end], text[end + 4:]
    return "", text


def _strip_noise(body):
    """Drop fenced code blocks and verbatim blockquote lines — not knowledge body."""
    body = re.sub(r"```.*?```", "", body, flags=re.DOTALL)
    body = re.sub(r"~~~.*?~~~", "", body, flags=re.DOTALL)
    lines = [ln for ln in body.splitlines() if not re.match(r"\s*>", ln)]
    return "\n".join(lines)


def detect(text, pipeline_subject=None):
    """Scan a wiki page (frontmatter + body). Return {hard, advisory, pipeline_subject}.

    Each finding: {match, label, tier, allowed}. When pipeline_subject is true every
    finding is allowed=True and the hard list is emptied (downgraded — never blocks).
    """
    fm, body = _split_frontmatter(text)
    if pipeline_subject is None:
        pipeline_subject = bool(
            re.search(r"^\s*pipeline_subject\s*:\s*true\b", fm, re.M))
    scan = _strip_noise(body)
    for w in WHITELIST:
        scan = scan.replace(w, "")

    hard, advisory = [], []
    for pat, label in HARD_PATTERNS:
        for m in re.finditer(pat, scan):
            f = {"match": m.group(0), "label": label, "tier": "hard",
                 "allowed": pipeline_subject}
            (advisory if pipeline_subject else hard).append(f)
    for pat, label in ADVISORY_PATTERNS:
        for m in re.finditer(pat, scan):
            advisory.append({"match": m.group(0), "label": label,
                             "tier": "advisory", "allowed": pipeline_subject})
    return {"hard": hard, "advisory": advisory, "pipeline_subject": pipeline_subject}


def _fmt(findings):
    return "\n".join(f"    [{f['tier']}] {f['match']} — {f['label']}"
                     + ("  (allowed: pipeline_subject)" if f["allowed"] else "")
                     for f in findings)


def _report(label, res, show_advisory):
    out = []
    if res["hard"]:
        out.append(f"  HARD (blocks):\n{_fmt(res['hard'])}")
    if show_advisory and res["advisory"]:
        out.append(f"  advisory (confirm):\n{_fmt(res['advisory'])}")
    if out:
        print(f"== {label} ==")
        print("\n".join(out))


def _main(argv):
    show_advisory = "--all" in argv
    if "--stdin" in argv:
        res = detect(sys.stdin.read())
        _report("<stdin>", res, True)
        return 1 if res["hard"] else 0
    paths = [a for a in argv if not a.startswith("-")]
    rc = 0
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            res = detect(fh.read())
        _report(p, res, show_advisory)
        if res["hard"]:
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
