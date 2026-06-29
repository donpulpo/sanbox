#!/usr/bin/env bash
# Run this on your Mac (not in a CI/sandbox) -- it touches your local
# Python environment, ~/.claude, and launchd.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="$(command -v python3)"

if [[ "$(uname -s)" != "Darwin" ]]; then
    echo "This installer targets macOS (Keychain, osascript, launchd). Aborting." >&2
    exit 1
fi

echo "==> Installing Python dependencies"
"$PYTHON_BIN" -m pip install --user -r "$PROJECT_DIR/requirements.txt"
"$PYTHON_BIN" -m playwright install chromium

if [[ ! -f "$PROJECT_DIR/config.yaml" ]]; then
    echo "==> Creating config.yaml from config.example.yaml"
    cp "$PROJECT_DIR/config.example.yaml" "$PROJECT_DIR/config.yaml"
    echo "    Edit $PROJECT_DIR/config.yaml before relying on alerts (selectors/URLs need verification)."
fi

echo "==> Installing the /usage skill into ~/.claude/skills/usage"
mkdir -p "$HOME/.claude/skills"
ln -sfn "$PROJECT_DIR/skill/usage" "$HOME/.claude/skills/usage"

echo "==> Registering the UserPromptSubmit hook in ~/.claude/settings.json"
"$PYTHON_BIN" "$PROJECT_DIR/install_hook.py"

echo "==> Installing launchd job (runs every 30 min + at login)"
PLIST_DEST="$HOME/Library/LaunchAgents/com.jerome.ai-usage-check.plist"
sed -e "s|__PYTHON_BIN__|$PYTHON_BIN|g" -e "s|__PROJECT_DIR__|$PROJECT_DIR|g" \
    "$PROJECT_DIR/launchd/com.jerome.ai-usage-check.plist.template" > "$PLIST_DEST"
launchctl unload "$PLIST_DEST" 2>/dev/null || true
launchctl load "$PLIST_DEST"

cat <<EOF

==> Done. Remaining manual steps (these need a real login, so they can't be scripted):

1. Set secrets for the env this script/launchd job will see, e.g. in ~/.zshrc:
     export DEEPSEEK_API_KEY="..."
     export ANTHROPIC_ADMIN_API_KEY="..."   # Console -> Settings -> Admin API keys

2. Capture browser sessions for the two scraped sources:
     python3 "$PROJECT_DIR/auth/capture_session.py" claude
     python3 "$PROJECT_DIR/auth/capture_session.py" opencode

3. Verify the scrape selectors/URLs in config.yaml against the real pages
   (CLAUDE_WEB_DEBUG=1 python3 -c "from collectors import claude_web; print(claude_web.collect())"
   will dump a screenshot to data/claude_web_debug.png to help with this).

4. Try it: python3 "$PROJECT_DIR/core/aggregate.py" --notify
   Then in Claude Code: /usage
EOF
