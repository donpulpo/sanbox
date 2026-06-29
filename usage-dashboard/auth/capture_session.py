#!/usr/bin/env python3
"""One-time (and re-run-when-expired) interactive session capture.

Opens a real, visible browser window, lets you complete SSO login by hand,
then saves the authenticated session (cookies + local storage) into the
macOS Keychain. No password is ever read or stored by this script.

Usage:
    python3 capture_session.py claude
    python3 capture_session.py opencode
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from auth.keychain import set_secret  # noqa: E402

TARGETS = {
    "claude": {
        "login_url": "https://claude.ai/login",
        "landing_hint": "claude.ai",
        "keychain_key": "claude_web_session",
    },
    "opencode": {
        "login_url": "https://opencode.ai/login",  # adjust if the actual login URL differs
        "landing_hint": "opencode.ai",
        "keychain_key": "opencode_web_session",
    },
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=sorted(TARGETS))
    args = parser.parse_args()

    cfg = TARGETS[args.target]

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is not installed. Run: pip install -r requirements.txt && playwright install chromium",
              file=sys.stderr)
        sys.exit(1)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()
        page.goto(cfg["login_url"])

        print(f"\nA browser window has opened to {cfg['login_url']}.")
        print("Complete the SSO login by hand (including any 2FA).")
        input(f"Once you land on a logged-in {cfg['landing_hint']} page, press Enter here to capture the session... ")

        storage_state = context.storage_state()
        browser.close()

    set_secret(cfg["keychain_key"], json.dumps(storage_state))
    print(f"Session captured and stored in Keychain as '{cfg['keychain_key']}'.")
    print("Re-run this script for the same target whenever the collector reports an expired/auth error.")


if __name__ == "__main__":
    main()
