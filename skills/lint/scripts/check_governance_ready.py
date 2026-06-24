#!/usr/bin/env python3
"""check_governance_ready.py — WS7.3 enforcement: governance pre-write-back readiness check.

Before governance Stage B (spec §11.7 link-network rewrite) write-back, verify each `structural` candidate:
  (1) status is triaged (not open)
  (2) medium/deep tier → has a non-empty `## Debate artifacts` (tier verdict(s) must be persisted)
any missing → block (exit 1). Addresses the root cause "the only effective gate is human attention".

Scope: §11.7 structural pre-write-back check — `kind: redistill` is explicitly excluded (goes through /ingest §9); everything else (including missing kind) passes through the status gate.
link-rewrite plan completeness + write-auth readiness are handled by governance-orchestration.md's external orchestration, not by this script.

CLI:
  check_governance_ready.py <_governance/G-*.md> [...]
  check_governance_ready.py --self-test
"""
import sys
import re


def _frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    fm = {}
    if m:
        for line in m.group(1).splitlines():
            mm = re.match(r"^(\w+):\s*(.*)$", line)
            if mm:
                fm[mm.group(1)] = mm.group(2).strip()
    return fm


def check_text(text, name="<candidate>"):
    fm = _frontmatter(text)
    kind = fm.get("kind", "").strip()
    status = fm.get("status", "").strip()
    if kind == "redistill":
        return []   # redistill → /ingest §9 Stage B; not §11.7 write-back, out of scope
    issues = []
    if status in ("", "open"):
        issues.append(f"{name}: status='{status or 'missing'}' — not triaged "
                      f"(need triaged-fast/medium/deep before §11.7 write-back)")
    if status in ("triaged-medium", "triaged-deep"):
        m = re.search(r"##\s*Debate artifacts\s*\n(.+)", text, re.DOTALL)
        body = m.group(1).strip() if m else ""
        if len(body) < 20:
            issues.append(f"{name}: {status} structural candidate missing a non-empty "
                          f"'## Debate artifacts' section (tier verdicts must persist for resume/audit)")
    return issues


def _self_test():
    ok = True
    cases_bad = [
        ("---\nkind: structural\nstatus: open\n---\n## Evidence\nx\n", "open/not-triaged"),
        ("---\nkind: structural\nstatus: triaged-deep\n---\n## Evidence\nx\n", "missing debate artifacts"),
    ]
    cases_good = [
        ("---\nkind: structural\nstatus: triaged-deep\n---\n## Debate artifacts\n"
         "Reader/Comparator/Distiller/Critic outputs + MODERATOR_RECONCILE: both families pass.\n", "deep+debate"),
        ("---\nkind: structural\nstatus: triaged-fast\n---\n## Evidence\nx\n", "fast (no debate needed)"),
        ("---\nkind: redistill\nstatus: open\n---\n", "redistill (out of scope)"),
    ]
    for src, hint in cases_bad:
        if not check_text(src, "<neg>"):
            print(f"SELF-TEST FAIL: missed [{hint}]"); ok = False
        else:
            print(f"  neg ok ({hint})")
    for src, hint in cases_good:
        if check_text(src, "<pos>"):
            print(f"SELF-TEST FAIL: false positive [{hint}]"); ok = False
        else:
            print(f"  pos ok ({hint})")
    return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "--self-test":
        sys.exit(0 if _self_test() else 1)
    found = []
    for p in a:
        found += check_text(open(p, encoding="utf-8").read(), p)
    for x in found:
        print(x)
    sys.exit(1 if found else 0)
