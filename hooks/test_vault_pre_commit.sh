#!/usr/bin/env bash
# test_vault_pre_commit.sh — fixture for W1 (§6b): commit-boundary authorization of
# staged knowledge pages. Each case builds a throwaway git repo, stages content, and
# runs the canonical pre-commit hook. Covers the §6b fixture (no/expired/mismatched/valid
# auth) plus the documented log.md durable-record path. Run: bash test_vault_pre_commit.sh
set -u
HOOK="$(cd "$(dirname "$0")" && pwd)/vault-pre-commit.sh"
PASS=0; FAIL=0
ok(){ if [ "$1" = "$2" ]; then echo "PASS $3"; PASS=$((PASS+1)); else echo "FAIL $3 (got $1 want $2)"; FAIL=$((FAIL+1)); fi; }

mkrepo(){
  d="$(mktemp -d)"
  ( cd "$d" && git init -q && git config user.email t@t && git config user.name t \
    && mkdir -p wiki/sources && printf -- '---\ntitle: seed\ntype: source\n---\nseed\n' > wiki/sources/seed.md \
    && printf 'log\n' > wiki/log.md && git add -A && git commit -qm seed ) >/dev/null 2>&1
  printf '%s' "$d"
}
run(){ ( cd "$1" && bash "$HOOK" >/dev/null 2>&1; echo $? ); }
page(){ printf -- '---\ntitle: %s\ntype: source\n---\nbody text\n' "$1"; }
authfile(){ printf '{"event":"%s","created":"%s","ttl_minutes":30,"run_id":"t","targets":["%s"]}' "$2" "$3" "$4" > "$1/.write-auth.json"; }
NOW="$(date -u +%Y-%m-%dT%H:%M:%S+00:00)"
OLD="2000-01-01T00:00:00+00:00"

# 1: valid auth covers page (log present but does NOT name it) -> ALLOW (auth authorizes)
R="$(mkrepo)"; page x > "$R/wiki/sources/x.md"; authfile "$R" distill-stageb "$NOW" "wiki/sources/x.md"
printf 'log\nunrelated\n' > "$R/wiki/log.md"; ( cd "$R" && git add wiki/sources/x.md wiki/log.md )
ok "$(run "$R")" 0 "valid auth covers page -> allow"

# 2: NO auth, log names the page -> ALLOW (durable committed record)
R="$(mkrepo)"; page x > "$R/wiki/sources/x.md"
printf 'log\nStage B wrote wiki/sources/x.md\n' > "$R/wiki/log.md"; ( cd "$R" && git add wiki/sources/x.md wiki/log.md )
ok "$(run "$R")" 0 "no auth + page in log -> allow"

# 3: NO auth, log does NOT name the page -> REJECT (drift)
R="$(mkrepo)"; page x > "$R/wiki/sources/x.md"
printf 'log\nunrelated entry\n' > "$R/wiki/log.md"; ( cd "$R" && git add wiki/sources/x.md wiki/log.md )
ok "$(run "$R")" 1 "no auth + page NOT in log -> reject (drift)"

# 4: expired auth present -> REJECT (even though log names the page)
R="$(mkrepo)"; page x > "$R/wiki/sources/x.md"; authfile "$R" distill-stageb "$OLD" "wiki/sources/x.md"
printf 'log\nwiki/sources/x.md\n' > "$R/wiki/log.md"; ( cd "$R" && git add wiki/sources/x.md wiki/log.md )
ok "$(run "$R")" 1 "expired auth present -> reject"

# 5: unsanctioned event -> REJECT
R="$(mkrepo)"; page x > "$R/wiki/sources/x.md"; authfile "$R" bogus "$NOW" "wiki/sources/x.md"
printf 'log\nwiki/sources/x.md\n' > "$R/wiki/log.md"; ( cd "$R" && git add wiki/sources/x.md wiki/log.md )
ok "$(run "$R")" 1 "unsanctioned event -> reject"

# 6: staged .write-auth.json -> REJECT (shape; artifact must never be committed)
R="$(mkrepo)"; page x > "$R/wiki/sources/x.md"; authfile "$R" distill-stageb "$NOW" "wiki/sources/x.md"
printf 'log\nwiki/sources/x.md\n' > "$R/wiki/log.md"; ( cd "$R" && git add -f .write-auth.json wiki/sources/x.md wiki/log.md )
ok "$(run "$R")" 1 "staged .write-auth.json -> reject"

# 7: guarded page staged but NO wiki/log.md staged -> REJECT (existing shape gate)
R="$(mkrepo)"; page x > "$R/wiki/sources/x.md"; ( cd "$R" && git add wiki/sources/x.md )
ok "$(run "$R")" 1 "guarded page without staged log.md -> reject"

# 8: drift-EDIT of an already-ingested page (OLD log line present) with NO new log entry -> REJECT
R="$(mkrepo)"; page x > "$R/wiki/sources/x.md"
printf 'log\nrun-1 wrote wiki/sources/x.md\n' > "$R/wiki/log.md"
( cd "$R" && git add wiki/sources/x.md wiki/log.md && git commit -qm seed-x ) >/dev/null 2>&1
printf -- '---\ntitle: x\ntype: source\n---\nDRIFTED BODY\n' > "$R/wiki/sources/x.md"
printf 'log\nrun-1 wrote wiki/sources/x.md\nrun-2 unrelated cleanup\n' > "$R/wiki/log.md"
( cd "$R" && git add wiki/sources/x.md wiki/log.md )
ok "$(run "$R")" 1 "drift-edit existing page, OLD log line only (no NEW entry) -> reject"

# 9: valid auth but staged page NOT in targets[] and not in log -> REJECT (mismatch-target)
R="$(mkrepo)"; page x > "$R/wiki/sources/x.md"; authfile "$R" distill-stageb "$NOW" "wiki/sources/other.md"
printf 'log\nno mention\n' > "$R/wiki/log.md"; ( cd "$R" && git add wiki/sources/x.md wiki/log.md )
ok "$(run "$R")" 1 "valid auth, target mismatch + not in log -> reject"

# 10: standalone wiki/index.md drift (no auth, no companion authorized page) -> REJECT
R="$(mkrepo)"; printf '# index drift\n' > "$R/wiki/index.md"
printf 'log\nunrelated\n' > "$R/wiki/log.md"; ( cd "$R" && git add wiki/index.md wiki/log.md )
ok "$(run "$R")" 1 "standalone index.md drift (no auth, no companion) -> reject"

# 11: staged DELETION of a guarded page without auth -> REJECT
R="$(mkrepo)"; ( cd "$R" && git rm -q wiki/sources/seed.md && printf 'log\ncleanup\n' > wiki/log.md && git add wiki/log.md )
ok "$(run "$R")" 1 "unauthorized staged delete of guarded page -> reject"

# 12: a NEW log line for .../abc.md must NOT authorize sibling .../a.md (substring boundary)
R="$(mkrepo)"; page a > "$R/wiki/sources/a.md"
printf 'log\nrun wrote wiki/sources/abc.md\n' > "$R/wiki/log.md"; ( cd "$R" && git add wiki/sources/a.md wiki/log.md )
ok "$(run "$R")" 1 "new log line for abc.md does NOT authorize a.md (boundary) -> reject"

echo; echo "pre-commit W1 fixture: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
