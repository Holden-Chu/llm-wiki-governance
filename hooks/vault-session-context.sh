#!/usr/bin/env bash
# vault-session-context.sh
# SessionStart hook (Claude) / session_start (Codex) for the knowledge vault.
# Class: observer (fail-safe — any error path exits 0 with no output).
# Injects active campaign binding verdicts (_campaigns/*/binding-verdicts.md) and an
# open _governance/ candidate count via additionalContext. This is enforcement
# REDUNDANCY: the primary loader is the orchestrator Read-first step (spec §11.3).
# Silent when there is no active campaign AND no open candidate (noise control).

exec 2>/dev/null

INPUT="$(cat 2>/dev/null || true)"

python3 - "$INPUT" <<'PY' 2>/dev/null || true
import json, sys, pathlib

def out(msg):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": msg,
    }}))
    sys.exit(0)

try:
    data = json.loads(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else {}
except Exception:
    data = {}

# Vault root detected from cwd (no hard-coded path): LLM_WIKI_VAULT_ROOT
# override, else walk up from cwd to the nearest vault marker.
import os
_OVERRIDE = os.environ.get("LLM_WIKI_VAULT_ROOT")
_MARKERS = (".vault-meta.toml", ".llm-wiki-managed")

def _detect_vault(cwd):
    if _OVERRIDE:
        root = pathlib.Path(_OVERRIDE).expanduser().resolve()
        return root if (cwd == root or root in cwd.parents) else None
    for d in [cwd] + list(cwd.parents):
        if any((d / m).exists() for m in _MARKERS):
            return d
    return None

try:
    cwd = pathlib.Path(data.get("cwd") or ".").resolve()
    VAULT = _detect_vault(cwd)
    if VAULT is None:
        sys.exit(0)
except Exception:
    sys.exit(0)

parts = []

try:
    verdict_files = sorted((VAULT / "_campaigns").glob("*/binding-verdicts.md"))
    for vf in verdict_files:
        body = vf.read_text(encoding="utf-8", errors="replace")
        if len(body) > 8000:
            body = body[:8000] + "\n[truncated — Read the file for the full verdict set]"
        rel = vf.relative_to(VAULT)
        parts.append(f"ACTIVE CAMPAIGN BINDING VERDICTS ({rel}) — binding for every ingest/governance run this session:\n{body}")
except Exception:
    pass

try:
    gov = VAULT / "_governance"
    if gov.is_dir():
        names = []
        for f in sorted(gov.glob("G-*.md")):
            try:
                head = f.read_text(encoding="utf-8", errors="replace")[:600]
                if "status: open" in head:
                    names.append(f.stem)
            except Exception:
                continue
        if names:
            parts.append(
                f"OPEN GOVERNANCE CANDIDATES ({len(names)}): " + ", ".join(names)
                + " — resolution belongs to /lint governance (R21); deferred candidates may carry "
                  "binding interim verdict states (read the candidate file before touching its pages)."
            )
except Exception:
    pass

if parts:
    out("\n\n".join(parts))
sys.exit(0)
PY

exit 0
