#!/usr/bin/env python3
"""SessionStart hook - project vault selection prompt.

Reviews live under project-review/<vault>/<name>/, grouped by
research-domain vault. When >=2 vaults exist (or a legacy flat layout
- project-review/<name>/ with no vault level - is detected) and
$PROJECT_VAULT is unset, inject additionalContext telling Claude to
ask the user which vault to use for the session and persist the
choice as $PROJECT_VAULT. Stays silent in single-vault, empty, or
already-resolved cases so most sessions see no extra context.

Contract: SessionStart hooks may emit a JSON blob on stdout. We use:

    {"hookSpecificOutput":
      {"hookEventName":"SessionStart","additionalContext":"..."}}
"""
from __future__ import annotations

import json
import os
from pathlib import Path

REPO_ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd()))
PROJECT_REVIEW = REPO_ROOT / "project-review"

# Sub-folders that mark a directory as a review project rather than a
# vault grouping - mirrors the skeleton /extractor-init creates.
PROJECT_MARKERS = ("contexte.md", "extraction", "screening")


def is_project_dir(path: Path) -> bool:
    return path.is_dir() and any((path / m).exists() for m in PROJECT_MARKERS)


# If the user already picked a vault for this shell, don't re-prompt.
if os.environ.get("PROJECT_VAULT", "").strip():
    raise SystemExit(0)

if not PROJECT_REVIEW.is_dir():
    raise SystemExit(0)

top_level = [p for p in PROJECT_REVIEW.iterdir() if p.is_dir()]

legacy_projects = [p for p in top_level if is_project_dir(p)]
vault_dirs = [
    p for p in top_level
    if p not in legacy_projects and any(is_project_dir(c) for c in p.iterdir() if c.is_dir())
]

ambiguous = len(vault_dirs) >= 2 or (legacy_projects and vault_dirs)
if not ambiguous:
    raise SystemExit(0)

vault_names = sorted(p.name for p in vault_dirs)
message_parts = [
    f"Multi-project TallyBib detected. Available vaults: {', '.join(vault_names)}."
]
if legacy_projects:
    message_parts.append(
        f"Also found {len(legacy_projects)} legacy flat project(s) directly "
        f"under project-review/ (no vault grouping): "
        f"{', '.join(sorted(p.name for p in legacy_projects))}."
    )

message_parts.append(
    "BEFORE running /extractor-init, /extractor-table, or any "
    "/extractor-screen-* command without an explicit <vault>/<name> "
    "argument, ASK THE USER which vault to use for this session.\n\n"
    "Once chosen, persist it for the whole session by merging into "
    ".claude/settings.local.json:\n\n"
    '  { "env": { "PROJECT_VAULT": "<chosen-vault>" } }\n\n'
    "(merge with the existing settings.local.json - do NOT clobber "
    "the permissions block).\n\n"
    "Alternative: prefix every Bash tool call with "
    "PROJECT_VAULT=<chosen-vault>. The settings.local.json route is "
    "preferred since it survives sub-agents and avoids forgetting "
    "the prefix."
)

print(json.dumps({
    "hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "additionalContext": "\n\n".join(message_parts),
    }
}))
