---
name: usage
description: Show current AI usage/budget status across Claude Pro, Claude API, DeepSeek, and opencode (subscription % + reset time, API balances/spend). Use when the user asks about their AI usage, budget, quota, or how much they have left on any of these platforms.
argument-hint: "[--refresh]"
allowed-tools: "Bash(python3 *)"
---

Run the usage dashboard script and report its output to the user as a short table.

By default this reads the last cached snapshot (fast, no network/browser calls). If the
user passes `--refresh` (or asks for "current"/"live"/"latest" data), pass `--refresh`
through so the script does a live pull from every source first.

```bash
python3 "${CLAUDE_PLUGIN_ROOT:-$CLAUDE_PROJECT_DIR/usage-dashboard}/skill/usage/run.py" $ARGUMENTS
```

Present the result as a compact table with columns: Source, Status, Detail. Flag any
source at or above its warn/critical threshold clearly (e.g. with a short note), and
surface any `ERROR` rows verbatim so the user knows a collector needs attention
(expired session, missing API key, etc.) rather than silently omitting them.
