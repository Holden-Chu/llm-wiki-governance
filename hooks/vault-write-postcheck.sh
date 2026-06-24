#!/usr/bin/env bash
# vault-write-postcheck.sh
# PostToolUse hook for the knowledge vault — the W0=cannot backstop (§6b W3). When a runtime
# cannot DENY at PreToolUse (e.g. Codex apply_patch, deny semantics unverified in 0.130.0),
# an unauthorized wiki knowledge write lands as a dirty file the next pipeline step could
# read as canonical. This hook fires right AFTER the write, re-checks .write-auth.json, and
# REVERTS any unauthorized guarded page within the same turn (tracked → git checkout HEAD;
# untracked → remove) before the next read. Legit Stage B writes are safe: their
# .write-auth.json is present at write time (this hook sees it) and is deleted only as the
# batch's final act. Class: enforcer-repair (fail-safe — any error exits 0, no action).
# Threat model: LLM drift, not adversary — there is a tiny intra-turn window before this
# fires; a pure zero-window block needs W0=can (PreToolUse exit-2 honored). Vault root is
# detected (no hard-coded path), same markers as vault-write-guard.

INPUT="$(cat 2>/dev/null || true)"
[ -z "$INPUT" ] && exit 0

python3 - "$INPUT" <<'PY'
import json, re, sys, os, pathlib, datetime, subprocess

def done(msgs=None):
    if msgs:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": "VAULT WRITE POST-CHECK (§6b W3): " + " | ".join(msgs),
        }}))
    sys.exit(0)

try:
    data = json.loads(sys.argv[1])
except Exception:
    done()

tool_name = (data.get("tool_name") or "").strip()
tool_input = data.get("tool_input") or {}

_OVERRIDE = os.environ.get("LLM_WIKI_VAULT_ROOT")
VAULT_OVERRIDE = pathlib.Path(_OVERRIDE).expanduser().resolve() if _OVERRIDE else None
VAULT_MARKERS = (".vault-meta.toml", ".llm-wiki-managed")

def vault_root_for(rp):
    if VAULT_OVERRIDE is not None:
        try:
            rp.relative_to(VAULT_OVERRIDE); return VAULT_OVERRIDE
        except Exception:
            return None
    for d in [rp] + list(rp.parents):
        for m in VAULT_MARKERS:
            if (d / m).exists():
                return d
    return None

# collect written paths + deletes from the patch (codex BLOCKER: deletes were ignored)
paths, deletes = [], []
try:
    if tool_name in ("Write", "Edit"):
        fp = tool_input.get("file_path")
        if fp:
            paths.append(pathlib.Path(fp).expanduser())
    elif tool_name == "apply_patch":
        cmd = tool_input.get("command") or ""
        if isinstance(cmd, str):
            for pat in (r"\*\*\*\s+Add\s+File:\s+(.+)",
                        r"\*\*\*\s+Update\s+File:\s+(.+)",
                        r"\*\*\*\s+Move to:\s+(.+)"):
                for m in re.finditer(pat, cmd):
                    paths.append(pathlib.Path(m.group(1).strip()))
            for m in re.finditer(r"\*\*\*\s+Delete\s+File:\s+(.+)", cmd):
                deletes.append(pathlib.Path(m.group(1).strip()))
    else:
        done()
except Exception:
    done()
if not paths and not deletes:
    done()

GUARDED_DIRS = {"sources", "concepts", "entities", "syntheses"}
EVENTS = {"distill-stageb", "governance-stageb", "query-crystallize", "lint-repair", "curator-manual"}

def is_guarded(rel):
    parts = rel.parts
    if not parts or parts[0] != "wiki":
        return False
    return (len(parts) >= 3 and parts[1] in GUARDED_DIRS) or \
           (len(parts) == 2 and parts[1] in ("index.md", "log.md"))

def authorized(rp, vault):
    authp = vault / ".write-auth.json"
    if not authp.is_file():
        return False
    try:
        auth = json.loads(authp.read_text(encoding="utf-8"))
    except Exception:
        return False
    if auth.get("event") not in EVENTS:
        return False
    try:
        raw = str(auth.get("created")).replace("Z", "+00:00")
        m = re.search(r'([+-]\d{2})(\d{2})$', raw)
        if m:
            raw = raw[:m.start()] + m.group(1) + ":" + m.group(2)
        created = datetime.datetime.fromisoformat(raw)
        ttl = float(auth.get("ttl_minutes", 30))
        now = datetime.datetime.now(created.tzinfo) if created.tzinfo else datetime.datetime.now()
        if (now - created).total_seconds() > ttl * 60:
            return False
    except Exception:
        return False
    norm = set()
    for t in (auth.get("targets") or []):
        try:
            tp = pathlib.Path(str(t)).expanduser()
            tp = tp if tp.is_absolute() else (vault / tp)
            norm.add(str(tp.resolve()))
        except Exception:
            continue
    return str(rp) in norm

def revert(rp, vault):
    rel = str(rp.relative_to(vault))
    try:
        tracked = subprocess.run(["git", "-C", str(vault), "ls-files", "--error-unmatch", rel],
                                 capture_output=True, text=True, timeout=15).returncode == 0
    except Exception:
        tracked = False
    try:
        if tracked:
            cp = subprocess.run(["git", "-C", str(vault), "checkout", "HEAD", "--", rel],
                                capture_output=True, text=True, timeout=15)
            if cp.returncode != 0:
                return f"FAILED to revert {rel} (git checkout rc={cp.returncode}) — inspect/clean manually"
            return f"reverted unauthorized write to {rel} (restored from HEAD)"
        rp.unlink()
        return f"removed unauthorized new file {rel}"
    except Exception:
        return f"FAILED to auto-revert unauthorized write to {rel} — inspect/clean manually"

msgs = []
cwd = data.get("cwd") or "."
for p in paths:
    try:
        rp = p if p.is_absolute() else (pathlib.Path(cwd) / p)
        rp = rp.resolve()
        vault = vault_root_for(rp)
        if vault is None:
            continue
        rel = rp.relative_to(vault)
        if not is_guarded(rel):
            continue
        if authorized(rp, vault):
            continue
        if rp.exists():
            msgs.append(revert(rp, vault))
        else:
            # guarded + unauthorized but no longer present → moved/renamed away (apply_patch
            # `Move to:` to an unguarded path); restore the source from HEAD (codex NEW-ISSUE).
            cpv = subprocess.run(["git", "-C", str(vault), "checkout", "HEAD", "--", str(rel)],
                                 capture_output=True, text=True, timeout=15)
            if cpv.returncode == 0:
                msgs.append(f"restored guarded {rel} moved/renamed away (from HEAD)")
    except Exception:
        continue
# unauthorized DELETION of a guarded page → restore from HEAD (codex BLOCKER: deletes were
# unhandled). A sanctioned delete (in the auth manifest) is left alone.
for p in deletes:
    try:
        rp = (p if p.is_absolute() else (pathlib.Path(cwd) / p)).resolve()
        vault = vault_root_for(rp)
        if vault is None:
            continue
        rel = rp.relative_to(vault)
        if not is_guarded(rel) or authorized(rp, vault):
            continue
        cp = subprocess.run(["git", "-C", str(vault), "checkout", "HEAD", "--", str(rel)],
                            capture_output=True, text=True, timeout=15)
        if cp.returncode == 0:
            msgs.append(f"restored unauthorized deletion of {rel} (from HEAD)")
        else:
            msgs.append(f"FAILED to restore deleted {rel} (rc={cp.returncode}) — inspect manually")
    except Exception:
        continue
done(msgs)
PY
exit 0
