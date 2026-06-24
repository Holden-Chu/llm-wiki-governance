#!/usr/bin/env python3
"""vault_meta.py — load <vault>/.vault-meta config (single source of truth for the
per-deployment values the engine used to hard-code).

One loader, many mounts (so each skill/script doesn't re-read the file its own way):
  - SKILL preflight (ingest / lint / query / tidy)   — user / language / marker / folders
  - lib/write_auth.py                                 — vault folder names
  - skills/*/scripts/* (packet_linter, check_governance_ready)
  - orchestrator (driver)                             — own routing/gating only: critic policy / review_mode / tier (role agents get NO personalized injection)

Tool-neutral: the runtime (Claude / Codex) does NOT parse this file; only this loader
does, so both tools share ONE TOML with no per-tool adapter.

Mode — decides what a MISSING config means:
  LLM_WIKI_VAULT_MODE = canonical | template            (explicit override)
  unset → <vault>/.llm-wiki-managed sentinel present ⇒ canonical, else template
  canonical + missing/empty config → raise            (a real deployment MUST be configured;
                                                        refuse to silently guess — spec F5)
  template  + missing config       → neutral defaults, source="defaults"  (bootstrap an example)
  malformed TOML (either mode)     → raise

Pure stdlib (tomllib, Python 3.11+); no network; reads only — never writes.

CLI:
  vault_meta.py [--vault DIR]     # print resolved config + source + mode (observability)
  vault_meta.py --self-test       # delegates to test_vault_meta.py
"""
import copy
import os
import sys

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover — see spec §10 Q1 (pre-3.11 JSON fallback)
    tomllib = None

CONFIG_NAME = ".vault-meta.toml"
SENTINEL_NAME = ".llm-wiki-managed"
VALID_MODES = ("canonical", "template")

# Leaf type schema — unknown keys warn (forward-compat), wrong types raise (fail loud).
SCHEMA = {
    "user.display_name": str,
    "user.name": str,
    "language.writeback_label": str,
    "language.writeback_code": str,
    "vault.root": str,
    "vault.marker": str,
    "vault.folders.raw": str,
    "vault.folders.dialogs": str,
    "vault.folders.writings": str,
    "vault.folders.wiki": str,
    "vault.folders.governance": str,
    "vault.folders.proposals": str,
    "vault.folders.campaigns": str,
    "tiers.default": str,
    "tiers.autonomous_deep.all_cross_family_unavailable": str,
    "tiers.autonomous_deep.content_disagree": str,
    "review_mode.default": str,
    "critic.gate.cross_family_unavailable": str,
    "critic.gate.cross_families": list,
    # NB: critic.gate.same_family is intentionally NOT a key — it is runtime-derived
    # (the drafting runtime's family); a static config value would never be consumed.
}

# Neutral defaults — reached ONLY in template mode with no config (a canonical
# deployment fails loud instead). Deliberately neutral placeholder values (not a real deployment's), so an accidental
# template fall-through is obviously wrong rather than silently adopting a real config.
DEFAULTS = {
    "user": {"display_name": "User", "name": "User"},
    "language": {"writeback_label": "English", "writeback_code": "en"},
    "vault": {
        "root": ".",
        "marker": "",
        "folders": {
            "raw": "raw", "dialogs": "dialogs", "writings": "writings",
            "wiki": "wiki", "governance": "_governance",
            "proposals": "_proposals", "campaigns": "_campaigns",
        },
    },
    "tiers": {
        "default": "deep",
        "autonomous_deep": {
            "all_cross_family_unavailable": "downgrade_to_medium",
            "content_disagree": "defer",
        },
    },
    "review_mode": {"default": "supervised"},
    "critic": {
        "gate": {
            "cross_family_unavailable": "downgrade",
            "cross_families": ["codex", "claude", "gemini"],
        }
    },
}


def _walk_leaves(data, prefix=""):
    for k, v in data.items():
        path = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            yield from _walk_leaves(v, path)
        else:
            yield path, v


def _validate(data):
    """Return list of warning strings (unknown keys). Raise TypeError on a wrong leaf type."""
    warnings = []
    for path, value in _walk_leaves(data):
        expected = SCHEMA.get(path)
        if expected is None:
            warnings.append(f"unknown key in {CONFIG_NAME}: {path}")
            continue
        if not isinstance(value, expected):
            raise TypeError(
                f"{CONFIG_NAME} key '{path}': expected {expected.__name__}, "
                f"got {type(value).__name__}")
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    return warnings


class VaultMeta:
    """Resolved config + provenance. source ∈ {explicit, defaults}; mode ∈ {canonical, template}."""

    def __init__(self, data, source, mode, warnings=None):
        self._data = data
        self.source = source
        self.mode = mode
        self.warnings = warnings or []

    def get(self, dotted, default=None):
        cur = self._data
        for part in dotted.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return default
        return cur

    def require(self, dotted):
        sentinel = object()
        v = self.get(dotted, sentinel)
        if v is sentinel:
            raise KeyError(f"{CONFIG_NAME} missing required key: {dotted}")
        return v

    # --- convenience accessors used across preflights / scripts (user.* is metadata-only: read via .get/.require, never injected) ---
    @property
    def language_label(self):
        return self.require("language.writeback_label")

    @property
    def marker(self):
        return self.get("vault.marker", "")

    @property
    def folders(self):
        return self.get("vault.folders", {})

    def folder(self, name):
        return self.require(f"vault.folders.{name}")

    def resolved_summary(self):
        """Key resolved values for the SKILL-preflight observability line (spec §5).
        Only CONSUMED keys appear — user.* / language.writeback_code are metadata-only
        and excluded on purpose: changing them must not move any observable output
        (spec §5 dead-key negative test). same_family is absent: runtime-derived."""
        return {
            "config source": self.source,
            "mode": self.mode,
            "language_label": self.get("language.writeback_label"),
            "marker": self.get("vault.marker"),
            "folders": self.folders,
            "tiers.default": self.get("tiers.default"),
            "review_mode.default": self.get("review_mode.default"),
            "critic.gate.cross_family_unavailable": self.get("critic.gate.cross_family_unavailable"),
            "critic.gate.cross_families": self.get("critic.gate.cross_families"),
            "tiers.autonomous_deep": self.get("tiers.autonomous_deep"),
        }


def detect_mode(vault="."):
    env = os.environ.get("LLM_WIKI_VAULT_MODE")
    if env is not None and env.strip():
        m = env.strip().lower()
        if m not in VALID_MODES:
            raise ValueError(
                f"LLM_WIKI_VAULT_MODE must be one of {VALID_MODES}, got '{env}'")
        return m
    if os.path.exists(os.path.join(vault, SENTINEL_NAME)):
        return "canonical"
    return "template"


def load(vault="."):
    """Load <vault>/.vault-meta.toml → VaultMeta. See module docstring for mode semantics."""
    mode = detect_mode(vault)
    path = os.path.join(vault, CONFIG_NAME)

    if not os.path.exists(path):
        if mode == "canonical":
            raise FileNotFoundError(
                f"canonical mode but no {CONFIG_NAME} at {os.path.abspath(path)} — "
                f"a configured deployment must ship its config (refusing to guess; spec F5). "
                f"Set LLM_WIKI_VAULT_MODE=template to bootstrap with neutral defaults.")
        return VaultMeta(copy.deepcopy(DEFAULTS), source="defaults", mode=mode)

    if tomllib is None:
        raise RuntimeError(
            "tomllib unavailable (needs Python 3.11+); see spec §10 Q1 for the JSON fallback")
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except Exception as e:
        raise ValueError(f"malformed {CONFIG_NAME} at {os.path.abspath(path)}: {e}")

    if not data:
        if mode == "canonical":
            raise ValueError(
                f"canonical mode but {CONFIG_NAME} is empty at {os.path.abspath(path)}")
        return VaultMeta(copy.deepcopy(DEFAULTS), source="defaults", mode=mode)

    warnings = _validate(data)
    return VaultMeta(data, source="explicit", mode=mode, warnings=warnings)


def _main(argv):
    if "--self-test" in argv:
        here = os.path.dirname(os.path.abspath(__file__))
        os.execv(sys.executable, [sys.executable, os.path.join(here, "test_vault_meta.py")])
    vault = "."
    if "--vault" in argv:
        vault = argv[argv.index("--vault") + 1]
    m = load(vault)
    print(f"config source={m.source} mode={m.mode}")
    for k, v in m.resolved_summary().items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
