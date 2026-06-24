#!/usr/bin/env python3
"""packet_linter.py — distiller packet completeness self-check (spec §8 / orchestration).

Before dispatching the Critic, the orchestrator runs this on the distiller packet
(`body_ops` / `new_drafts` — the literal prose to write) to catch the
"summary-as-prose / imperative placeholder" drift.
Any HARD hit → INSUFFICIENT-FOR-DRAFT, route back to the Distiller; do NOT send a
half-baked packet to the Critic.

Pure stdlib. This is the scriptable backstop the spec deferred as a Part 2 candidate
(prose-level self-check is weak insurance; this makes it mechanical).

CLI:
  packet_linter.py <packet.md> [...]   # exit 1 if any finding
  packet_linter.py --stdin             # read one packet from stdin
  packet_linter.py --self-test
"""
import re
import sys

# Imperative placeholders / stubs = body_ops is NOT literal prose yet.
BANNED = [
    (r"fill in with", "fill in with…"),
    (r"\bTODO\b", "TODO"),
    (r"\bplaceholder\b", "placeholder"),
    (r"<[^>\n]{1,40}>", "<…>-style stub"),
]


def lint_text(text, name="<packet>"):
    issues = []
    for i, line in enumerate(text.splitlines(), 1):
        for pat, label in BANNED:
            if re.search(pat, line, re.IGNORECASE):
                issues.append(f"{name}:{i}: imperative placeholder/stub [{label}] → {line.strip()[:70]}")
    return issues


def _self_test():
    ok = True
    bad = [
        ("TODO: add example here", "TODO"),
        ("the mechanism is <insert mechanism>", "<…> stub"),
        ("fill in with the source quote", "fill in"),
    ]
    good = [
        "WHEN the condition holds THEN the expected result BECAUSE the mechanism.",
        "its failure mode is over-generalizing to situations where it does not apply.",
    ]
    for src, hint in bad:
        if not lint_text(src, "<neg>"):
            print(f"SELF-TEST FAIL: missed [{hint}]: {src!r}"); ok = False
        else:
            print(f"  neg ok ({hint})")
    for src in good:
        if lint_text(src, "<pos>"):
            print(f"SELF-TEST FAIL: false positive: {src!r}"); ok = False
        else:
            print("  pos ok")
    return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "--self-test":
        sys.exit(0 if _self_test() else 1)
    if a[0] == "--stdin":
        found = lint_text(sys.stdin.read(), "<stdin>")
    else:
        found = []
        for p in a:
            found += lint_text(open(p, encoding="utf-8").read(), p)
    for x in found:
        print(x)
    sys.exit(1 if found else 0)
