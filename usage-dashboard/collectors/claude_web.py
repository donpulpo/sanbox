"""Claude.ai Pro/Max subscription usage collector.

There is no public API for this -- claude.ai only renders it in the
Settings -> Usage UI. This collector drives a real (headless) browser using
a persisted, Keychain-stored session captured once via
auth/capture_session.py (see that file's docstring).

NEEDS VERIFICATION: the usage page URL and the CSS selectors below are
best-effort. Run with CLAUDE_WEB_DEBUG=1 to dump a screenshot + the page
text to data/claude_web_debug.* so you can correct the selectors in
config.yaml once you've captured a real session.
"""
import json
import os
import re
from pathlib import Path

from core.schema import UsageRecord, now_iso, error_record
from auth.keychain import get_secret

DEFAULT_USAGE_URL = "https://claude.ai/settings/usage"
DEBUG_DIR = Path(__file__).resolve().parent.parent / "data"


def collect(usage_url: str = DEFAULT_USAGE_URL,
            pct_selector: str = "[data-testid='usage-percent']",
            reset_selector: str = "[data-testid='usage-reset']") -> UsageRecord:
    session_json = get_secret("claude_web_session")
    if not session_json:
        return error_record("claude_pro", "subscription",
                             "no stored session; run: python3 auth/capture_session.py claude")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return error_record("claude_pro", "subscription", "playwright not installed")

    storage_state = json.loads(session_json)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(storage_state=storage_state)
            page = context.new_page()
            page.goto(usage_url, wait_until="networkidle")

            if "/login" in page.url:
                browser.close()
                return error_record("claude_pro", "subscription",
                                     "session expired; re-run: python3 auth/capture_session.py claude")

            if os.environ.get("CLAUDE_WEB_DEBUG"):
                DEBUG_DIR.mkdir(exist_ok=True)
                page.screenshot(path=str(DEBUG_DIR / "claude_web_debug.png"), full_page=True)
                (DEBUG_DIR / "claude_web_debug.txt").write_text(page.inner_text("body"))

            pct_text = page.locator(pct_selector).first.inner_text(timeout=5000)
            reset_text = page.locator(reset_selector).first.inner_text(timeout=5000)
            browser.close()
    except Exception as exc:  # Playwright raises various specific errors; surface all of them
        return error_record("claude_pro", "subscription", f"scrape failed: {exc}")

    pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", pct_text)
    if not pct_match:
        return error_record("claude_pro", "subscription", f"could not parse percentage from: {pct_text!r}")

    return UsageRecord(
        source="claude_pro",
        kind="subscription",
        checked_at=now_iso(),
        ok=True,
        used_pct=float(pct_match.group(1)),
        resets_at=reset_text.strip(),
    )
