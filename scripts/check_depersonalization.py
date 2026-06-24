#!/usr/bin/env python3
"""De-personalization guard — fails (exit 1) on any leak-critical personal token ANYWHERE in
the repository (the whole product + native files + templates + hooks + docs).

Two layers:
  1. GENERIC patterns (below) — committed, and deliberately name NO ONE: absolute home paths,
     email addresses, dev-timeline dates, and localized (CJK) text. Safe to publish.
  2. An OPTIONAL local denylist — `.depersonalization-denylist` at the repo root (gitignored,
     never published). One Python regex per line; the scanner adds these to the checks if the
     file is present. This is where deployment-specific literals live — a maintainer's name,
     a private vault path, internal tool/project names, a private taxonomy — so a LOCAL/prep
     run catches them across the whole repo WITHOUT those literals ever shipping in this file.
     See `.depersonalization-denylist.example`.

Run in CI on every push / PR and before flipping the repo public. Pure stdlib; no network.
(This file and the denylist are skipped — they would necessarily contain the patterns.)
"""
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SELF = os.path.abspath(__file__)
SCAN_EXT = (".md", ".py", ".toml", ".json", ".yaml", ".yml", ".sh", ".txt")
SCAN_NAMES = {"LICENSE"}                          # extensionless files to include
SKIP_DIRS = {".git", "__pycache__", "node_modules"}
# Intentionally-localized files: the CJK rule is skipped for these (a deliberate bilingual
# README is not a leak). All OTHER rules still apply to them.
ALLOW_CJK = {"README.zh-TW.md"}
CJK_RULE = "CJK (localized text)"
DENYLIST_NAME = ".depersonalization-denylist"

# GENERIC personal-info patterns — committed, name no one. (Owner-specific literals live in
# the optional local denylist, not here, so this published file leaks nothing.)
GENERIC = [
    ("absolute home path", re.compile(r"/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/")),
    ("email address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    # dev-timeline dates, scoped to 202x so year-2000 test fixtures / offset examples (+08:00)
    # are not flagged; placeholders like YYYY-MM-DD and <ISO-8601 timestamp> are not dates.
    ("dev date (timeline)", re.compile(r"\b202\d-[01]\d-[0-3]\d\b")),
    ("CJK (localized text)", re.compile(r"[　-〿㐀-䶿一-鿿＀-￯]")),
]


def _load_denylist():
    """Optional owner-specific patterns from <root>/.depersonalization-denylist (gitignored).
    One regex per line; '#' comments and blank lines ignored. Absent → generic-only (public)."""
    path = os.path.join(ROOT, DENYLIST_NAME)
    rules = []
    if not os.path.isfile(path):
        return rules
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            try:
                rules.append(("owner denylist (local)", re.compile(s)))
            except re.error as e:
                print(f"warning: bad regex in {DENYLIST_NAME}: {s!r} ({e})", file=sys.stderr)
    return rules


def _files():
    skip_files = {SELF, os.path.join(ROOT, DENYLIST_NAME),
                  os.path.join(ROOT, DENYLIST_NAME + ".example")}
    for dp, dns, fns in os.walk(ROOT):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            p = os.path.join(dp, fn)
            if os.path.abspath(p) in skip_files:
                continue
            if fn.endswith(SCAN_EXT) or fn in SCAN_NAMES:
                yield p


def main():
    rules = GENERIC + _load_denylist()
    local = any(name == "owner denylist (local)" for name, _ in rules)
    hits = []
    for path in _files():
        rel = os.path.relpath(path, ROOT)
        skip_cjk = rel in ALLOW_CJK
        try:
            with open(path, encoding="utf-8") as fh:
                for i, line in enumerate(fh, 1):
                    for name, rx in rules:
                        if name == CJK_RULE and skip_cjk:
                            continue
                        if rx.search(line):
                            hits.append((name, rel, i, line.strip()[:90]))
        except (UnicodeDecodeError, OSError):
            continue
    if hits:
        print(f"DE-PERSONALIZATION FAIL: {len(hits)} leak-critical hit(s)")
        for name, rel, i, snip in hits[:80]:
            print(f"  [{name}] {rel}:{i}: {snip}")
        return 1
    scope = "generic + local denylist" if local else "generic patterns (no local denylist present)"
    print(f"de-personalization OK: 0 leak-critical tokens across the repository [{scope}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
