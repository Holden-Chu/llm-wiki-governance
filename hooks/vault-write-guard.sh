#!/usr/bin/env bash
# vault-write-guard.sh
# PreToolUse hook for the knowledge vault. Two concerns, keyed on the TARGET PATH (not cwd):
#   1. wiki knowledge pages (sources|concepts|entities|syntheses/** + index.md + log.md):
#      require a fresh <vault>/.write-auth.json whose targets[] contains the path.
#      Sanctioned events: distill-stageb | governance-stageb | query-crystallize |
#      lint-repair | curator-manual (spec: distillation-pipeline.md §9/§11.7).
#      wiki/instructions.md and other operational files are EXEMPT.
#   2. raw/ immutability (vault golden rule #2): overwriting an existing raw file is
#      always blocked; creating a new raw file is allowed (capture); Edits must change
#      only whitelisted frontmatter fields, verified frontmatter-aware.
#   3. context/wiki-purpose.md scope charter (F-A6): editable only via a curator-manual
#      write-auth; autonomous / pipeline writes are blocked (wiki can't rewrite its charter).
# Vault root is DETECTED, not hard-coded: an explicit LLM_WIKI_VAULT_ROOT override,
# else walk up from the target path to the nearest vault marker (.vault-meta.toml — the
# config that defines a vault — or the .llm-wiki-managed sentinel). Works for any deployment.
# Class: enforcer (fail-OPEN — script error exits 0/allow; blocks only on a positive
# determination). Claude: exit 2 + stderr reason. Codex (apply_patch): block semantics
# unverified — emits additionalContext instead. Threat model is LLM drift, not adversary.

INPUT="$(cat 2>/dev/null || true)"
[ -z "$INPUT" ] && exit 0

python3 - "$INPUT" <<'PY'
import json, re, sys, os, pathlib, datetime

ALLOW = 0
BLOCK = 2

def allow():
    sys.exit(ALLOW)

def block(reason, runtime):
    if runtime == "claude":
        print(reason, file=sys.stderr)
        sys.exit(BLOCK)
    # Codex PreToolUse deny semantics unverified (0.130.0): advisory context instead.
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "additionalContext": "WRITE-GUARD VIOLATION (advisory on this runtime): " + reason,
    }}))
    sys.exit(ALLOW)

try:
    data = json.loads(sys.argv[1])
except Exception:
    allow()

tool_name = (data.get("tool_name") or "").strip()
tool_input = data.get("tool_input") or {}

# --- vault root detection (no hard-coded path) ---
_OVERRIDE = os.environ.get("LLM_WIKI_VAULT_ROOT")
VAULT_OVERRIDE = pathlib.Path(_OVERRIDE).expanduser().resolve() if _OVERRIDE else None
VAULT_MARKERS = (".vault-meta.toml", ".llm-wiki-managed")

def vault_root_for(rp):
    """Nearest enclosing vault root of a resolved path (marker dir), or None."""
    if VAULT_OVERRIDE is not None:
        try:
            rp.relative_to(VAULT_OVERRIDE)
            return VAULT_OVERRIDE
        except Exception:
            return None
    for d in [rp] + list(rp.parents):
        for marker in VAULT_MARKERS:
            if (d / marker).exists():
                return d
    return None

# ---- collect (path, kind) writes; kind: write|edit ----
writes, runtime = [], "claude"
try:
    if tool_name in ("Write", "Edit"):
        fp = tool_input.get("file_path")
        if fp:
            writes.append((pathlib.Path(fp).expanduser(), tool_name.lower()))
    elif tool_name == "apply_patch":
        runtime = "codex"
        cmd = tool_input.get("command") or ""
        if isinstance(cmd, str):
            for m in re.finditer(r"\*\*\*\s+Add\s+File:\s+(.+)", cmd):
                writes.append((pathlib.Path(m.group(1).strip()), "write"))
            for m in re.finditer(r"\*\*\*\s+(?:Update|Delete)\s+File:\s+(.+)", cmd):
                writes.append((pathlib.Path(m.group(1).strip()), "edit"))
            for m in re.finditer(r"\*\*\*\s+Move to:\s+(.+)", cmd):
                writes.append((pathlib.Path(m.group(1).strip()), "write"))
    else:
        allow()
except Exception:
    allow()

if not writes:
    allow()

def under_vault(p):
    """Resolve p (against cwd if relative); return (resolved_path, vault_root) or (None, None)."""
    try:
        rp = p if p.is_absolute() else (pathlib.Path(data.get("cwd") or ".") / p)
        rp = rp.resolve()
        root = vault_root_for(rp)
        if root is None:
            return None, None
        rp.relative_to(root)
        return rp, root
    except Exception:
        return None, None

GUARDED_DIRS = {"sources", "concepts", "entities", "syntheses"}
EVENTS = {"distill-stageb", "governance-stageb", "query-crystallize",
          "lint-repair", "curator-manual"}
SPEC = "${CLAUDE_PLUGIN_ROOT}/pipeline/distillation-pipeline.md"

def check_auth(rp, vault):
    rel = rp.relative_to(vault)
    auth_path = vault / ".write-auth.json"
    how = (f"Generate it via the sanctioned write path's approval step (spec {SPEC} §9 / §11.7): "
           "after the gate passes (supervised: human per item; autonomous: the tier's critic gate, §2), write {event, targets[], created, ttl_minutes, run_id} "
           "with the COMPLETE target manifest (pages + index.md + log.md + link-rewrite holders), "
           "then retry. Delete the artifact when the write batch is done.")
    if not auth_path.is_file():
        return f"wiki write to {rel} has no .write-auth.json authorization artifact. {how}"
    try:
        auth = json.loads(auth_path.read_text(encoding="utf-8"))
    except Exception:
        return f"wiki write to {rel}: .write-auth.json is unreadable/invalid JSON. {how}"
    ev = auth.get("event")
    if ev not in EVENTS:
        return f"wiki write to {rel}: .write-auth.json event '{ev}' is not a sanctioned write path ({', '.join(sorted(EVENTS))})."
    rid = auth.get("run_id")
    if not (isinstance(rid, str) and rid.strip()):
        return f"wiki write to {rel}: .write-auth.json has no run_id (every batch must be run-bound)."
    if not isinstance(auth.get("targets"), list):
        return f"wiki write to {rel}: .write-auth.json targets must be a list."
    try:
        raw_created = str(auth.get("created")).replace("Z", "+00:00")
        # Normalize a colon-less timezone offset (+0800 → +08:00); Python <3.11
        # fromisoformat rejects the colon-less form. (R5: a valid +0800 stamp was blocked.)
        m = re.search(r'([+-]\d{2})(\d{2})$', raw_created)
        if m:
            raw_created = raw_created[:m.start()] + m.group(1) + ":" + m.group(2)
        created = datetime.datetime.fromisoformat(raw_created)
        ttl = float(auth.get("ttl_minutes", 30))
        if not (0 < ttl <= 1440):
            return f"wiki write to {rel}: .write-auth.json ttl_minutes {ttl:g} out of bounds (0-1440)."
        now = datetime.datetime.now(created.tzinfo) if created.tzinfo else datetime.datetime.now()
        if (now - created).total_seconds() > ttl * 60:
            return (f"wiki write to {rel}: .write-auth.json expired ({ttl:.0f}-minute TTL). "
                    "Re-approve and regenerate the artifact.")
    except Exception:
        return f"wiki write to {rel}: .write-auth.json has a missing/unparseable 'created' timestamp."
    targets = auth.get("targets") or []
    norm = set()
    for t in targets:
        try:
            tp = pathlib.Path(str(t)).expanduser()
            tp = tp if tp.is_absolute() else (vault / tp)
            norm.add(str(tp.resolve()))
        except Exception:
            continue
    if str(rp) not in norm:
        return (f"wiki write to {rel}: path not in the authorized target manifest. "
                "If this write is part of the approved batch, the manifest is incomplete — "
                "add the path and regenerate the artifact (manifest must list pages + index.md "
                "+ log.md + every link-rewrite holder).")
    return None

FM_ALWAYS = {"ingested", "ingested_date"}                      # Stage B write-back
FM_CLASSIFY = {"topic", "topics", "tags", "type", "ingested",  # while ingested: false
               "source", "source_url"}

def frontmatter_span(text):
    if not text.startswith("---"):
        return None
    end = text.find("\n---", 3)
    if end == -1:
        return None
    return (0, end + len("\n---"))

def fm_keys(fm_text):
    return {m.group(1) for m in re.finditer(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:", fm_text, re.M)}

def check_raw_edit(rp, rel):
    old = tool_input.get("old_string") or ""
    new = tool_input.get("new_string") or ""
    if not old:
        return f"raw/ edit on {rel}: cannot verify a frontmatter-only change (no old_string) — raw/ bodies are immutable (golden rule #2)."
    try:
        text = rp.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None  # cannot read -> cannot positively determine a violation -> allow
    span = frontmatter_span(text)
    if span is None:
        return f"raw/ edit on {rel}: file has no frontmatter block; raw/ bodies are immutable."
    if text.count(old) != 1:
        return f"raw/ edit on {rel}: old_string is not unique in the file — cannot prove the edit stays inside frontmatter."
    pos = text.find(old)
    if not (pos >= span[0] and pos + len(old) <= span[1]):
        return f"raw/ edit on {rel}: edit touches the body; raw/ bodies are immutable (only frontmatter whitelist fields may change)."
    before = text[span[0]:span[1]]
    sim = text[:pos] + new + text[pos + len(old):]
    span2 = frontmatter_span(sim)
    if span2 is None:
        return f"raw/ edit on {rel}: the edit breaks the frontmatter fence."
    after = sim[span2[0]:span2[1]]
    ingested_false = re.search(r"^ingested\s*:\s*false\s*$", before, re.M) is not None
    whitelist = FM_ALWAYS | (FM_CLASSIFY if ingested_false else set())
    changed = set()
    b_lines = {l for l in before.splitlines()}
    for l in after.splitlines():
        if l not in b_lines:
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:", l)
            changed.add(m.group(1) if m else "<non-field line>")
    for l in b_lines - set(after.splitlines()):
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:", l)
        changed.add(m.group(1) if m else "<non-field line>")
    bad = changed - whitelist - {"---"}
    if bad:
        state = "ingested: false" if ingested_false else "ingested is not false (file locked)"
        return (f"raw/ edit on {rel}: changes non-whitelisted frontmatter field(s) {sorted(bad)} "
                f"({state}; whitelist here: {sorted(whitelist)}).")
    return None

try:
    for p, kind in writes:
        rp, vault = under_vault(p)
        if rp is None:
            continue
        rel = rp.relative_to(vault)
        parts = rel.parts
        # --- concern 1: wiki knowledge pages ---
        if parts[0] == "wiki":
            guarded = (len(parts) >= 3 and parts[1] in GUARDED_DIRS) or \
                      (len(parts) == 2 and parts[1] in ("index.md", "log.md"))
            if guarded:
                reason = check_auth(rp, vault)
                if reason:
                    block(reason, runtime)
        # --- concern 2: raw/ immutability ---
        # instructions.md is an operational file (no frontmatter, not a capture) — EXEMPT,
        # same as wiki/instructions.md under concern 1 (spec §3 "operational files unguarded").
        elif parts[0] == "raw" and rp.suffix == ".md" and rel.name != "instructions.md":
            if kind == "write" and rp.exists():
                block(f"raw/ overwrite of existing {rel} is never sanctioned (golden rule #2); only NEW capture files may be written.", runtime)
            elif kind == "edit" and rp.exists():
                if runtime == "codex":
                    # apply_patch hunks are not parsed field-by-field in v1; flag for visibility.
                    block(f"raw/ edit on {rel}: frontmatter-aware verification unavailable for apply_patch in v1 — keep edits to whitelisted frontmatter fields only.", runtime)
                else:
                    reason = check_raw_edit(rp, rel)
                    if reason:
                        block(reason, runtime)
        # --- concern 3: the wiki-purpose scope charter (F-A6) — manual-only ---
        elif str(rel) == "context/wiki-purpose.md":
            # full validation (event/run_id/list-targets/TTL + this path in targets[]) AND the
            # event must be curator-manual specifically — a stale or mis-targeted artifact must
            # not rewrite the scope charter (F-A6; codex NEW-ISSUE: was event-only).
            reason = check_auth(rp, vault)
            ev = None
            try:
                ev = json.loads((vault / ".write-auth.json").read_text(encoding="utf-8")).get("event")
            except Exception:
                ev = None
            if reason is not None or ev != "curator-manual":
                block("context/wiki-purpose.md is the scope charter (F-A6): editable only via an explicit "
                      "curator-manual edit (a valid, unexpired .write-auth.json with event='curator-manual' "
                      "that lists this path) — never an autonomous or pipeline write. The wiki may not "
                      "rewrite its own scope standard.", runtime)
except SystemExit:
    raise
except Exception:
    allow()

allow()
PY
code=$?
[ "$code" -eq 2 ] && exit 2
exit 0
