#!/usr/bin/env bash
# test_vault_postcheck.sh — fixture for W3 (§6b): PostToolUse revert of unauthorized writes.
# PostToolUse fires AFTER the write, so each case first materializes the written file (the
# write already happened), then runs the hook with the matching apply_patch command and
# asserts the file is reverted (drift) or kept (authorized / not guarded). Run: bash test_vault_postcheck.sh
set -u
HOOK="$(cd "$(dirname "$0")" && pwd)/vault-write-postcheck.sh"
PASS=0; FAIL=0
ok(){ if [ "$1" = "$2" ]; then echo "PASS $3"; PASS=$((PASS+1)); else echo "FAIL $3 (got '$1' want '$2')"; FAIL=$((FAIL+1)); fi; }

mkrepo(){
  d="$(mktemp -d)"
  ( cd "$d" && git init -q && git config user.email t@t && git config user.name t \
    && : > .vault-meta.toml && mkdir -p wiki/sources writings \
    && printf -- '---\ntitle: seed\ntype: source\n---\nORIGINAL\n' > wiki/sources/seed.md \
    && git add -A && git commit -qm seed ) >/dev/null 2>&1
  printf '%s' "$d"
}
post(){ printf '%s' "$2" | ( cd "$1" && bash "$HOOK" >/dev/null 2>&1 ); }
NOW="$(date -u +%Y-%m-%dT%H:%M:%S+00:00)"

# A: drift Add of a new guarded page, NO auth -> removed
V="$(mkrepo)"; printf 'drift body\n' > "$V/wiki/sources/x.md"
post "$V" "{\"tool_name\":\"apply_patch\",\"tool_input\":{\"command\":\"*** Add File: wiki/sources/x.md\"},\"cwd\":\"$V\"}"
[ -e "$V/wiki/sources/x.md" ] && ok present absent "drift Add (no auth) -> file removed" || ok absent absent "drift Add (no auth) -> file removed"

# B: Add of a guarded page WITH valid auth covering it -> kept
V="$(mkrepo)"; printf 'authorized body\n' > "$V/wiki/sources/y.md"
printf '{"event":"distill-stageb","created":"%s","ttl_minutes":30,"run_id":"t","targets":["wiki/sources/y.md"]}' "$NOW" > "$V/.write-auth.json"
post "$V" "{\"tool_name\":\"apply_patch\",\"tool_input\":{\"command\":\"*** Add File: wiki/sources/y.md\"},\"cwd\":\"$V\"}"
[ -e "$V/wiki/sources/y.md" ] && ok present present "authorized Add -> file kept" || ok absent present "authorized Add -> file kept"

# C: drift Update of a tracked guarded page, NO auth -> restored from HEAD
V="$(mkrepo)"; printf -- '---\ntitle: seed\ntype: source\n---\nORIGINAL\nDRIFT APPENDED\n' > "$V/wiki/sources/seed.md"
post "$V" "{\"tool_name\":\"apply_patch\",\"tool_input\":{\"command\":\"*** Update File: wiki/sources/seed.md\"},\"cwd\":\"$V\"}"
if grep -q "DRIFT APPENDED" "$V/wiki/sources/seed.md"; then ok dirty clean "drift Update (no auth) -> restored from HEAD"; else ok clean clean "drift Update (no auth) -> restored from HEAD"; fi

# D: write to a non-guarded path -> untouched
V="$(mkrepo)"; printf 'note\n' > "$V/writings/note.md"
post "$V" "{\"tool_name\":\"apply_patch\",\"tool_input\":{\"command\":\"*** Add File: writings/note.md\"},\"cwd\":\"$V\"}"
[ -e "$V/writings/note.md" ] && ok present present "non-guarded write -> kept" || ok absent present "non-guarded write -> kept"

# E: Claude Edit drift on a tracked guarded page, NO auth -> restored
V="$(mkrepo)"; printf -- '---\ntitle: seed\ntype: source\n---\nORIGINAL\nCLAUDE DRIFT\n' > "$V/wiki/sources/seed.md"
post "$V" "{\"tool_name\":\"Edit\",\"tool_input\":{\"file_path\":\"$V/wiki/sources/seed.md\"},\"cwd\":\"$V\"}"
if grep -q "CLAUDE DRIFT" "$V/wiki/sources/seed.md"; then ok dirty clean "Claude Edit drift (no auth) -> restored"; else ok clean clean "Claude Edit drift (no auth) -> restored"; fi

# F: drift DELETE of a tracked guarded page, NO auth -> restored from HEAD
V="$(mkrepo)"; rm "$V/wiki/sources/seed.md"
post "$V" "{\"tool_name\":\"apply_patch\",\"tool_input\":{\"command\":\"*** Delete File: wiki/sources/seed.md\"},\"cwd\":\"$V\"}"
[ -e "$V/wiki/sources/seed.md" ] && ok present present "drift Delete (no auth) -> restored from HEAD" || ok absent present "drift Delete (no auth) -> restored from HEAD"

# G: guarded source MOVED to an unguarded path (apply_patch Update + Move to) -> source restored
V="$(mkrepo)"; rm "$V/wiki/sources/seed.md"; mkdir -p "$V/notes"; printf 'moved\n' > "$V/notes/seed.md"
post "$V" "{\"tool_name\":\"apply_patch\",\"tool_input\":{\"command\":\"*** Update File: wiki/sources/seed.md\n*** Move to: notes/seed.md\"},\"cwd\":\"$V\"}"
[ -e "$V/wiki/sources/seed.md" ] && ok present present "guarded source moved to unguarded path -> restored" || ok absent present "guarded source moved away -> restored"

echo; echo "postcheck W3 fixture: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
