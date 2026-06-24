#!/usr/bin/env bash
# vault-stop-check.sh
# Stop hook (Claude + Codex) for the knowledge vault. Class: observer — ADVISORY ONLY.
# Deliberately downgraded from blocking (downgraded by a review finding):
# git status cannot distinguish this-session changes from pre-existing dirty state, so a
# hard block would produce chronic false positives. The hard edge is vault-pre-commit.sh.
# Reports: (1) wiki/ knowledge pages modified while wiki/log.md is untouched;
#          (2) a leftover .write-auth.json (should be deleted after each write batch;
#              it is inert after its TTL, but leftovers indicate an unfinished Stage B);
#          (3) residual transient work-state (_proposals/<run-id>/, _governance/G-*.md):
#              a terminal run's close-out should have swept these (A5); mid-flight = ignore.
#              ADVISORY ONLY — the hook cannot tell terminal from mid-flight, so it never deletes.
# Fail-safe: any error path exits 0 with no output.

exec 2>/dev/null

INPUT="$(cat 2>/dev/null || true)"

python3 - "$INPUT" <<'PY' 2>/dev/null || true
import json, sys, pathlib, subprocess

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

notes = []

try:
    r = subprocess.run(["git", "-C", str(VAULT), "status", "--porcelain"],
                       capture_output=True, text=True, timeout=15)
    lines = r.stdout.splitlines()
    wiki_dirty = [l[3:] for l in lines
                  if l[3:].startswith("wiki/") and not l[3:].startswith("wiki/log.md")]
    log_dirty = any(l[3:].startswith("wiki/log.md") for l in lines)
    if wiki_dirty and not log_dirty:
        notes.append(
            "wiki/ pages are modified but wiki/log.md is not ("
            + ", ".join(wiki_dirty[:5]) + ("…" if len(wiki_dirty) > 5 else "")
            + "). If this session wrote them, append the run log entry before finishing "
              "(spec §9 Stage B step 3 + §2.5 audit trail). If the dirty state predates this session, ignore."
        )
except Exception:
    pass

try:
    if (VAULT / ".write-auth.json").is_file():
        notes.append(
            ".write-auth.json is still present at the vault root. Each sanctioned write "
            "batch must delete its authorization artifact when done (it expires by TTL, "
            "but a leftover usually means an unfinished Stage B — verify and clean up)."
        )
except Exception:
    pass

# (3) residual transient work-state — A5 close-out housekeeping backstop (advisory)
try:
    props = [p for p in (VAULT / "_proposals").glob("*") if p.is_dir()] \
        if (VAULT / "_proposals").is_dir() else []
    govs = list((VAULT / "_governance").glob("G-*.md")) \
        if (VAULT / "_governance").is_dir() else []
    leftovers = []
    if props:
        leftovers.append(f"{len(props)} _proposals/<run-id>/ dir(s)")
    if govs:
        leftovers.append(f"{len(govs)} _governance/G-*.md candidate(s)")
    if leftovers:
        notes.append(
            "transient work-state present: " + ", ".join(leftovers)
            + ". A terminal run's close-out sweeps terminal _proposals/ + resolved "
              "_governance/ (A5); if a run is mid-flight or these are still-open candidates, ignore."
        )
except Exception:
    pass

if notes:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "Stop",
        "additionalContext": "VAULT STOP CHECK (advisory): " + " | ".join(notes),
    }}))
sys.exit(0)
PY

exit 0
