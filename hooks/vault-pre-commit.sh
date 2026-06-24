#!/usr/bin/env bash
# vault-pre-commit.sh
# git pre-commit hook for the knowledge vault — the runtime-agnostic HARD EDGE of the
# write-path harness (covers Claude, Codex, and human writes at the staged boundary).
# Canonical copy: ${CLAUDE_PLUGIN_ROOT}/hooks/vault-pre-commit.sh
# Install (git does not track .git/hooks): cp this file to <vault>/.git/hooks/pre-commit && chmod +x
# Checks STAGED CONTENT ONLY (git diff --cached / git show :path — never the working tree):
#   1. staged wiki knowledge pages without a staged wiki/log.md update -> reject
#   2. a staged .write-auth.json (transient artifact; gitignored, but belt-and-braces) -> reject
#   3. frontmatter sanity on staged wiki *.md (--- fence + title: + type:) -> reject
# Class: enforcer (fail-open: if python/git itself errors, allow the commit).

python3 - <<'PY'
import re, subprocess, sys, os, json, datetime
# Shared codename detector (Part 1.7 A3) — single source of truth, also used by
# lint 13f / ingest Stage B / critic §5.15. Fail-open if unavailable.
sys.path.insert(0, os.path.expandvars("${CLAUDE_PLUGIN_ROOT}/lib"))
try:
    import codename_detector as _cd
except Exception:
    _cd = None

def staged_files():
    r = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
                       capture_output=True, text=True, timeout=30)
    return [l.strip() for l in r.stdout.splitlines() if l.strip()]

def staged_blob(path):
    r = subprocess.run(["git", "show", f":{path}"], capture_output=True, text=True, timeout=30)
    return r.stdout if r.returncode == 0 else None

def staged_deleted():
    try:
        r = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=D"],
                           capture_output=True, text=True, timeout=30)
        return [l.strip() for l in r.stdout.splitlines() if l.strip()]
    except Exception:
        return []

def added_log_lines():
    """ADDED lines of the staged wiki/log.md only (a NEW entry this commit) — never the whole
    append-only file (an old line must not authorize a fresh drift edit; codex BLOCKER)."""
    try:
        r = subprocess.run(["git", "diff", "--cached", "-U0", "--", "wiki/log.md"],
                           capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            return []
        return [l[1:] for l in r.stdout.splitlines()
                if l.startswith("+") and not l.startswith("+++")]
    except Exception:
        return []

try:
    files = staged_files()
except Exception:
    sys.exit(0)  # fail-open

problems = []
GUARDED = re.compile(r"^wiki/(sources|concepts|entities|syntheses)/.+\.md$|^wiki/index\.md$")
guarded_deletes = [f for f in staged_deleted() if GUARDED.match(f)]
# fail-CLOSED at the hard edge: once a guarded write/delete is staged, a later validation
# exception must REJECT, never silently allow (codex RISK).
guarded_present = any(GUARDED.match(f) for f in files) or bool(guarded_deletes)

try:
    if any(f == ".write-auth.json" or f.endswith("/.write-auth.json") for f in files):
        problems.append(".write-auth.json is staged — it is a transient authorization artifact and must never be committed (unstage it; it is gitignored).")

    guarded = [f for f in files if GUARDED.match(f)]
    if guarded and "wiki/log.md" not in files:
        problems.append(
            "staged wiki page(s) without a staged wiki/log.md update: "
            + ", ".join(guarded[:5]) + ("…" if len(guarded) > 5 else "")
            + " — every wiki write batch must carry its run-log entry (spec §9)."
        )

    # --- W1 (§6b): authorize staged guarded writes at the commit boundary (the hard edge) ---
    # Knowledge pages (4 dirs) need a valid .write-auth.json target OR a NEWLY-ADDED wiki/log.md
    # line naming them in THIS commit's staged diff. The auth artifact is transient (gitignored,
    # deleted post-batch) so the committed log is the durable record — but ONLY its added lines
    # count: an old append-only line must never authorize a fresh drift edit (codex BLOCKER).
    # index.md rides along (auth target / new log line / an authorized knowledge page present);
    # a standalone index rewrite with none of those is drift. log.md is the audit vehicle (NOT in
    # `guarded`), so it cannot self-authorize. A present .write-auth.json MUST be valid (sanctioned
    # event, nonempty run_id, list targets, bounded unexpired TTL). Staged DELETION of a guarded
    # page needs a valid auth target else it is drift. This block fails CLOSED (guarded_present).
    EVENTS = {"distill-stageb", "governance-stageb", "query-crystallize",
              "lint-repair", "curator-manual"}
    if guarded or guarded_deletes:
        auth_targets, auth_invalid = set(), None
        if os.path.isfile(".write-auth.json"):
            try:
                auth = json.loads(open(".write-auth.json", encoding="utf-8").read())
                ev, rid, tgts = auth.get("event"), auth.get("run_id"), auth.get("targets")
                if ev not in EVENTS:
                    auth_invalid = f".write-auth.json event '{ev}' is not a sanctioned write path."
                elif not (isinstance(rid, str) and rid.strip()):
                    auth_invalid = ".write-auth.json has no run_id."
                elif not isinstance(tgts, list):
                    auth_invalid = ".write-auth.json targets is not a list."
                else:
                    raw = str(auth.get("created")).replace("Z", "+00:00")
                    m = re.search(r'([+-]\d{2})(\d{2})$', raw)
                    if m:
                        raw = raw[:m.start()] + m.group(1) + ":" + m.group(2)
                    created = datetime.datetime.fromisoformat(raw)
                    ttl = float(auth.get("ttl_minutes", 30))
                    if not (0 < ttl <= 1440):
                        auth_invalid = f".write-auth.json ttl_minutes {ttl:g} out of bounds (0-1440)."
                    else:
                        now = datetime.datetime.now(created.tzinfo) if created.tzinfo else datetime.datetime.now()
                        if (now - created).total_seconds() > ttl * 60:
                            auth_invalid = f".write-auth.json expired ({ttl:.0f}-minute TTL)."
                        else:
                            for t in tgts:
                                auth_targets.add(os.path.normpath(str(t)))
            except Exception:
                auth_invalid = ".write-auth.json is present but unreadable/invalid JSON."
        if auth_invalid:
            problems.append("W1: " + auth_invalid + " A present authorization artifact must be valid — "
                            "unstage the write or regenerate it via the sanctioned Stage B path.")
        added = added_log_lines()
        def _authed(f):
            if os.path.normpath(f) in auth_targets:
                return True
            # boundary-aware: a NEW log line for .../abc.md must NOT authorize .../a.md (codex)
            pat = re.compile(re.escape(f[:-3]) + r"(?![\w/-])")
            return any(f in ln or pat.search(ln) for ln in added)
        knowledge = [f for f in guarded if f != "wiki/index.md"]
        authed_knowledge = [f for f in knowledge if _authed(f)]
        for f in knowledge:
            if not _authed(f):
                problems.append(
                    f"W1: staged knowledge page {f} is unauthorized — not a valid .write-auth.json "
                    "target and not named by a NEW wiki/log.md line in this commit. A sanctioned "
                    "write logs its page (spec §9 Stage B); neither signal = drift. Add its Stage B "
                    "log entry, or unstage it.")
        if "wiki/index.md" in guarded and not (_authed("wiki/index.md") or authed_knowledge):
            problems.append(
                "W1: staged wiki/index.md is unauthorized — no valid .write-auth.json target, no new "
                "wiki/log.md line, and no authorized knowledge-page write to accompany it; a "
                "standalone index rewrite is drift.")
        for f in guarded_deletes:
            if os.path.normpath(f) not in auth_targets:
                problems.append(
                    f"W1: staged DELETION of guarded page {f} without a valid .write-auth.json "
                    "target — a sanctioned delete (e.g. a governance merge) must list it in the "
                    "auth manifest; an unauthorized delete is drift.")

    for f in files:
        if not (f.startswith("wiki/") and f.endswith(".md")):
            continue
        if f in ("wiki/index.md", "wiki/log.md", "wiki/instructions.md", "wiki/tags.md"):
            continue
        body = staged_blob(f)
        if body is None:
            continue
        ok_fence = body.startswith("---") and body.find("\n---", 3) != -1
        fm = body[:body.find("\n---", 3)] if ok_fence else ""
        if not ok_fence:
            problems.append(f"{f}: staged content has no frontmatter fence.")
        else:
            if not re.search(r"^title\s*:", fm, re.M):
                problems.append(f"{f}: staged frontmatter is missing 'title:'.")
            if not re.search(r"^type\s*:", fm, re.M):
                problems.append(f"{f}: staged frontmatter is missing 'type:'.")
        if _cd is not None:
            res = _cd.detect(body)
            if res["hard"]:
                toks = ", ".join(sorted({h["match"] for h in res["hard"]}))
                problems.append(
                    f"{f}: staged wiki body carries pipeline codename(s) [{toks}] — "
                    "process language belongs in log.md / the proposal, never a knowledge page "
                    "(spec §5.15). Ambiguous R*/C*/D* are advisory (lint), not blocked here; "
                    "set frontmatter 'pipeline_subject: true' only for genuine pipeline-subject pages.")
except Exception:
    # fail-CLOSED if guarded paths are staged but validation raised (codex RISK); else fail-open.
    sys.exit(1 if guarded_present else 0)

if problems:
    print("vault pre-commit: rejected —", file=sys.stderr)
    for p in problems:
        print("  - " + p, file=sys.stderr)
    print("(fix and re-stage; bypass only with --no-verify if you are certain)", file=sys.stderr)
    sys.exit(1)
sys.exit(0)
PY
exit $?
