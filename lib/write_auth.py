#!/usr/bin/env python3
"""write_auth.py — produce/validate <vault>/.write-auth.json (spec §3 write-authorization artifact).

Shared by ingest Stage B (event `distill-stageb`) / governance (`governance-stageb`) /
query (`query-crystallize`) / lint (`lint-repair`) / `curator-manual`.

Pure stdlib; writes ONLY within the given vault dir (default cwd); no network.
(The hooks remain the enforcement edge; this lib is the shared producer/validator so
ingest/lint/query don't each re-implement the §3 artifact logic.)

CLI:
  write_auth.py generate <event> <run_id> <target> [<target>...]   # writes ./.write-auth.json
  write_auth.py validate <target>                                  # exit 0 iff authorized
  write_auth.py --self-test
"""
import json
import sys
import os
import datetime

VALID_EVENTS = {"distill-stageb", "governance-stageb", "query-crystallize",
                "lint-repair", "curator-manual"}


def _now_iso():
    return datetime.datetime.now().astimezone().isoformat()   # colon-offset, e.g. +08:00


def _abs(vault, t):
    return t if os.path.isabs(t) else os.path.abspath(os.path.join(vault, t))


def generate(event, run_id, targets, ttl_minutes=30, vault="."):
    if event not in VALID_EVENTS:
        raise ValueError(f"invalid event '{event}'; must be one of {sorted(VALID_EVENTS)}")
    if not run_id or not str(run_id).strip():
        raise ValueError("run_id must be a non-empty string")
    if not targets:
        raise ValueError("targets must be a non-empty list (an empty manifest authorizes nothing)")
    art = {"event": event,
           "targets": [_abs(vault, t) for t in targets],
           "created": _now_iso(),
           "ttl_minutes": ttl_minutes,
           "run_id": run_id}
    path = os.path.join(vault, ".write-auth.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(art, f, indent=2)
    return path, art


def _parse_created(s):
    return datetime.datetime.fromisoformat(s)


def validate(target, vault="."):
    """(ok, reason) — ok iff a fresh artifact authorizes writing `target`."""
    path = os.path.join(vault, ".write-auth.json")
    if not os.path.exists(path):
        return False, "no .write-auth.json"
    try:
        art = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        return False, f"unparseable artifact: {e}"
    try:
        created = _parse_created(art["created"])
        age = (datetime.datetime.now(created.tzinfo) - created).total_seconds()
    except Exception as e:
        return False, f"bad created: {e}"
    if age > art.get("ttl_minutes", 30) * 60:
        return False, "expired (TTL)"
    if _abs(vault, target) not in art.get("targets", []):
        return False, f"target not in manifest: {target}"
    return True, "ok"


def _self_test():
    import tempfile
    import time
    ok = True
    d = tempfile.mkdtemp()
    v, r = validate("a.md", d); ok &= (not v); print(f"  no-artifact → {v} ({r})")
    generate("distill-stageb", "run-x", ["a.md", "b.md"], vault=d)
    v, r = validate("a.md", d); ok &= v; print(f"  in-manifest → {v} ({r})")
    v, r = validate("c.md", d); ok &= (not v); print(f"  out-of-manifest → {v} ({r})")
    generate("lint-repair", "run-y", ["a.md"], ttl_minutes=0, vault=d)
    time.sleep(1)
    v, r = validate("a.md", d); ok &= (not v); print(f"  expired → {v} ({r})")
    try:
        generate("bogus", "r", ["a.md"], vault=d); ok = False; print("  invalid-event → NOT caught")
    except ValueError:
        print("  invalid-event → caught")
    try:
        generate("distill-stageb", "", ["a.md"], vault=d); ok = False; print("  empty-run_id → NOT caught")
    except ValueError:
        print("  empty-run_id → caught")
    try:
        generate("distill-stageb", "r", [], vault=d); ok = False; print("  empty-targets → NOT caught")
    except ValueError:
        print("  empty-targets → caught")
    return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "--self-test":
        sys.exit(0 if _self_test() else 1)
    if a[0] == "generate":
        if len(a) < 4:
            print("usage: generate <event> <run_id> <target> [<target>...]"); sys.exit(2)
        path, art = generate(a[1], a[2], a[3:])
        print(f"wrote {path}: {art['event']} / {len(art['targets'])} targets / ttl {art['ttl_minutes']}m")
    elif a[0] == "validate":
        v, r = validate(a[1]); print(r); sys.exit(0 if v else 1)
    else:
        print("usage: generate <event> <run_id> <target>... | validate <target> | --self-test"); sys.exit(2)
