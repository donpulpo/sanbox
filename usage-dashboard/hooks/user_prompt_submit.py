#!/usr/bin/env python3
"""UserPromptSubmit hook: surfaces any not-yet-seen budget threshold breach
as additional model context on your next prompt, then marks it acknowledged
so it doesn't repeat every turn. Reads only the local cache written by
core/aggregate.py (no network calls), so it stays fast (well under the 30s
hook timeout).

Wire this up in ~/.claude/settings.json -- see usage-dashboard/README.md.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALERT_STATE_PATH = ROOT / "data" / "alert_state.json"


def main() -> None:
    # Read (and ignore) stdin payload -- we don't need the prompt text itself.
    sys.stdin.read()

    if not ALERT_STATE_PATH.exists():
        return

    state = json.loads(ALERT_STATE_PATH.read_text())
    pending = {
        source: info for source, info in state.items()
        if info.get("last_alerted_severity") and not info.get("acknowledged_in_chat", True)
    }

    if not pending:
        return

    lines = ["[ai-usage-dashboard] Budget alert:"]
    for source, info in pending.items():
        lines.append(f"- {source}: {info['last_alerted_severity'].upper()} threshold crossed at {info.get('alerted_at', '?')}")
        info["acknowledged_in_chat"] = True

    ALERT_STATE_PATH.write_text(json.dumps(state, indent=2))

    print(json.dumps({
        "continue": True,
        "suppressOutput": False,
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": "\n".join(lines) + "\nMention this briefly to the user before continuing.",
        },
    }))


if __name__ == "__main__":
    main()
