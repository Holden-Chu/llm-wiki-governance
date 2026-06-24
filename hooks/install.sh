#!/usr/bin/env bash
# install.sh — wire the vault write-path hooks into git + your runtime(s).
# Usage:  hooks/install.sh /path/to/your/vault
#
# The hooks enforce the write-gate (see hooks/README.md): a wiki knowledge write needs a
# valid .write-auth.json; raw/ is immutable; the scope charter is curator-manual only.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"            # .../hooks
ROOT="$(cd "$HERE/.." && pwd)"                   # plugin root
VAULT="${1:?usage: hooks/install.sh <vault-root>}"
VAULT="$(cd "$VAULT" && pwd)"

# 1. git pre-commit — the runtime-agnostic HARD EDGE (git does not track .git/hooks, so this
#    is a copy you re-run after every clone).
if [ -d "$VAULT/.git" ]; then
  cp "$HERE/vault-pre-commit.sh" "$VAULT/.git/hooks/pre-commit"
  chmod +x "$VAULT/.git/hooks/pre-commit"
  echo "installed: $VAULT/.git/hooks/pre-commit"
else
  echo "warn: $VAULT is not a git repo — skipped pre-commit (the commit-boundary hard edge)"
fi

# 2. runtime PreToolUse/PostToolUse/SessionStart/Stop hooks — print the config to add.
cat <<EOF

Add these to your runtime config (the hooks resolve \${CLAUDE_PLUGIN_ROOT}; if you run them
outside a plugin, also export LLM_WIKI_VAULT_ROOT=$VAULT and CLAUDE_PLUGIN_ROOT=$ROOT):

── Claude Code  (~/.claude/settings.json → "hooks") ──
  "PreToolUse":  [{"matcher":"Write|Edit","hooks":[{"type":"command","command":"bash $ROOT/hooks/vault-write-guard.sh"}]}],
  "PostToolUse": [{"matcher":"Write|Edit","hooks":[{"type":"command","command":"bash $ROOT/hooks/vault-write-postcheck.sh"}]}],
  "SessionStart":[{"hooks":[{"type":"command","command":"bash $ROOT/hooks/vault-session-context.sh"}]}],
  "Stop":        [{"hooks":[{"type":"command","command":"bash $ROOT/hooks/vault-stop-check.sh"}]}]

── Codex CLI  (~/.codex/config.toml) ──
  [[hooks.PreToolUse]]
  matcher = "^apply_patch\$"
  [[hooks.PreToolUse.hooks]]
  type = "command"
  command = "bash $ROOT/hooks/vault-write-guard.sh"
  [[hooks.PostToolUse]]
  matcher = "^apply_patch\$"
  [[hooks.PostToolUse.hooks]]
  type = "command"
  command = "bash $ROOT/hooks/vault-write-postcheck.sh"
  # Codex prompts to TRUST each new hook hash on next interactive launch.

Verify: bash $ROOT/hooks/test_vault_hooks.sh && bash $ROOT/hooks/test_vault_pre_commit.sh && bash $ROOT/hooks/test_vault_postcheck.sh
EOF
