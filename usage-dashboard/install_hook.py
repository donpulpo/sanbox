#!/usr/bin/env python3
"""Safely merges the UserPromptSubmit hook entry into ~/.claude/settings.json
without clobbering any existing hooks/config already there."""
import json
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
SETTINGS_PATH = Path.home() / ".claude" / "settings.json"

HOOK_COMMAND = f"python3 {PROJECT_DIR / 'hooks' / 'user_prompt_submit.py'}"


def main() -> None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    settings = json.loads(SETTINGS_PATH.read_text()) if SETTINGS_PATH.exists() else {}

    hooks = settings.setdefault("hooks", {})
    entries = hooks.setdefault("UserPromptSubmit", [])

    already_installed = any(
        h.get("command") == HOOK_COMMAND
        for entry in entries
        for h in entry.get("hooks", [])
    )
    if already_installed:
        print("Hook already registered; leaving settings.json untouched.")
        return

    entries.append({
        "hooks": [
            {
                "type": "command",
                "command": HOOK_COMMAND,
                "timeout": 10,
            }
        ]
    })

    SETTINGS_PATH.write_text(json.dumps(settings, indent=2) + "\n")
    print(f"Registered hook in {SETTINGS_PATH}")


if __name__ == "__main__":
    main()
