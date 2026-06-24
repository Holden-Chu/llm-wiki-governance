#!/usr/bin/env bash
# test_vault_hooks.sh — fixture tests for the vault hooks' DETECTED vault root.
# The hooks carry NO hard-coded vault path: each detects the vault from a marker
# (.vault-meta.toml / .llm-wiki-managed) walking up from the target path (write-guard) or
# cwd (session-context / stop-check). Two independent temp vaults prove the detection is
# not pinned to any one path; an unmarked dir proves fail-open. Run: bash test_vault_hooks.sh
set -u
HOOKS="$(cd "$(dirname "$0")" && pwd)"
PASS=0; FAIL=0
ok(){ if [ "$1" = "$2" ]; then echo "PASS $3"; PASS=$((PASS+1)); else echo "FAIL $3 (got $1 want $2)"; FAIL=$((FAIL+1)); fi; }

mkvault(){ d="$(mktemp -d)"; : > "$d/.vault-meta.toml"; mkdir -p "$d/wiki/sources" "$d/raw" "$d/writings"; printf '%s' "$d"; }
guard(){ printf '%s' "$1" | bash "$HOOKS/vault-write-guard.sh" >/dev/null 2>&1; echo $?; }

# --- two independent temp vaults: detection must work for BOTH, identically ---
for V in "$(mkvault)" "$(mkvault)"; do
  rc=$(guard "{\"tool_name\":\"Write\",\"tool_input\":{\"file_path\":\"$V/wiki/sources/x.md\"},\"cwd\":\"$V\"}")
  ok "$rc" 2 "write-guard blocks unauthorized wiki write in detected vault"
  : > "$V/raw/existing.md"
  rc=$(guard "{\"tool_name\":\"Write\",\"tool_input\":{\"file_path\":\"$V/raw/existing.md\"},\"cwd\":\"$V\"}")
  ok "$rc" 2 "write-guard blocks raw/ overwrite in detected vault"
  rc=$(guard "{\"tool_name\":\"Write\",\"tool_input\":{\"file_path\":\"$V/writings/note.md\"},\"cwd\":\"$V\"}")
  ok "$rc" 0 "write-guard allows non-guarded path in detected vault"
done

# --- a wiki-shaped path OUTSIDE any vault (no marker) -> ALLOW (fail-open) ---
OUT="$(mktemp -d)"; mkdir -p "$OUT/wiki/sources"
rc=$(guard "{\"tool_name\":\"Write\",\"tool_input\":{\"file_path\":\"$OUT/wiki/sources/x.md\"},\"cwd\":\"$OUT\"}")
ok "$rc" 0 "write-guard allows wiki-shaped path with NO vault marker"

# --- LLM_WIKI_VAULT_ROOT override pins detection ---
V3="$(mkvault)"
rc=$(LLM_WIKI_VAULT_ROOT="$V3" bash -c "printf '%s' '{\"tool_name\":\"Write\",\"tool_input\":{\"file_path\":\"$V3/wiki/sources/x.md\"},\"cwd\":\"$V3\"}' | bash '$HOOKS/vault-write-guard.sh' >/dev/null 2>&1; echo \$?")
ok "$rc" 2 "write-guard honors LLM_WIKI_VAULT_ROOT override"

# --- session-context + stop-check run cleanly on a detected vault cwd ---
V4="$(mkvault)"
printf '%s' "{\"cwd\":\"$V4\"}" | bash "$HOOKS/vault-session-context.sh" >/dev/null 2>&1
ok "$?" 0 "session-context exits 0 on detected vault cwd"
printf '%s' "{\"cwd\":\"$V4\"}" | bash "$HOOKS/vault-stop-check.sh" >/dev/null 2>&1
ok "$?" 0 "stop-check exits 0 on detected vault cwd"

# --- scope charter (context/wiki-purpose.md): full curator-manual auth validation ---
NOW="$(date -u +%Y-%m-%dT%H:%M:%S+00:00)"
V5="$(mkvault)"; mkdir -p "$V5/context"
printf '{"event":"curator-manual","created":"%s","ttl_minutes":30,"run_id":"t","targets":["wiki/sources/x.md"]}' "$NOW" > "$V5/.write-auth.json"
rc=$(guard "{\"tool_name\":\"Write\",\"tool_input\":{\"file_path\":\"$V5/context/wiki-purpose.md\"},\"cwd\":\"$V5\"}")
ok "$rc" 2 "charter edit: curator-manual auth NOT listing the charter path -> blocked"
V6="$(mkvault)"; mkdir -p "$V6/context"
printf '{"event":"curator-manual","created":"%s","ttl_minutes":30,"run_id":"t","targets":["context/wiki-purpose.md"]}' "$NOW" > "$V6/.write-auth.json"
rc=$(guard "{\"tool_name\":\"Write\",\"tool_input\":{\"file_path\":\"$V6/context/wiki-purpose.md\"},\"cwd\":\"$V6\"}")
ok "$rc" 0 "charter edit: valid curator-manual auth listing the charter path -> allowed"

echo
echo "hooks fixture: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
