#!/usr/bin/env python3
"""check_parity.py — verify Claude (.md) ↔ Codex (.toml) agent parity (B5).

Single source of truth: the agents/ tree itself. Every pipeline ROLE agent (ingest-*) must
ship BOTH a Claude markdown adapter and a Codex TOML adapter, both non-empty. Cross-family
critic *analyzers* (*-analyzer) are runtime-specific by design and reported informationally,
not failed. CI runs this; a missing or empty role-agent half fails the build.

Pure stdlib. CLI:  scripts/check_parity.py   (exit 1 on any role-parity problem)
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLAUDE = os.path.join(ROOT, "agents", "claude")
CODEX = os.path.join(ROOT, "agents", "codex")


def bases(d, ext):
    if not os.path.isdir(d):
        return {}
    return {f[: -len(ext)]: os.path.join(d, f) for f in os.listdir(d) if f.endswith(ext)}


def is_role(name):
    return name.startswith("ingest-")


def main():
    claude = bases(CLAUDE, ".md")
    codex = bases(CODEX, ".toml")
    problems = []

    role_claude = {b for b in claude if is_role(b)}
    role_codex = {b for b in codex if is_role(b)}

    for b in sorted(role_claude - role_codex):
        problems.append(f"role agent {b}: agents/claude/{b}.md present but agents/codex/{b}.toml MISSING")
    for b in sorted(role_codex - role_claude):
        problems.append(f"role agent {b}: agents/codex/{b}.toml present but agents/claude/{b}.md MISSING")

    for b in sorted(role_claude & role_codex):
        if len(open(claude[b], encoding="utf-8").read().strip()) < 80:
            problems.append(f"role agent {b}: Claude adapter is empty/stub")
        if len(open(codex[b], encoding="utf-8").read().strip()) < 80:
            problems.append(f"role agent {b}: Codex adapter is empty/stub")

    paired = sorted(role_claude & role_codex)
    print(f"role-agent parity: {len(paired)} paired ({', '.join(paired) or 'none'})")

    analyzers = sorted({b for b in {**claude, **codex} if b.endswith("-analyzer")})
    if analyzers:
        info = []
        for b in analyzers:
            sides = []
            if b in claude:
                sides.append("claude")
            if b in codex:
                sides.append("codex")
            info.append(f"{b}[{'+'.join(sides)}]")
        print(f"critic analyzers (runtime-specific, informational): {', '.join(info)}")

    if problems:
        print("\nPARITY PROBLEMS:")
        for p in problems:
            print("  - " + p)
        return 1
    print("parity OK — every role agent ships both runtimes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
