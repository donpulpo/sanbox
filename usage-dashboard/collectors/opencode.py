"""opencode collectors: local API-key spend (proxy) + opencode Go subscription.

opencode has no public usage API for either of these, so we use two
different best-effort strategies:

1. `collect_local_spend()` -- opencode keeps local session/message logs on
   disk (token counts + a locally-computed cost estimate per message, based
   on a bundled pricing table). We aggregate those as a *proxy* for API-key
   spend. This is NOT authoritative billing data, just a local estimate.
   NEEDS VERIFICATION: confirm OPENCODE_DATA_DIR matches your install, and
   that the on-disk JSON shape still has `tokens`/`cost` fields -- opencode's
   storage format isn't a stable public contract.

2. `collect_go_subscription()` -- same approach as collectors/claude_web.py:
   drives a headless browser with a persisted, Keychain-stored session to
   scrape the Go plan's usage %% and reset window from its account page.
   NEEDS VERIFICATION: confirm the actual account/usage URL for your Go
   plan and adjust config.yaml's `opencode_go_usage_url` accordingly.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from core.schema import UsageRecord, now_iso, error_record
from auth.keychain import get_secret

CANDIDATE_DATA_DIRS = [
    Path.home() / ".local" / "share" / "opencode",
    Path.home() / "Library" / "Application Support" / "opencode",
    Path.home() / ".config" / "opencode",
]

DEFAULT_GO_USAGE_URL = "https://opencode.ai/account/usage"  # adjust once verified


def _find_data_dir() -> Path | None:
    override = os.environ.get("OPENCODE_DATA_DIR")
    if override:
        return Path(override)
    for candidate in CANDIDATE_DATA_DIRS:
        if candidate.exists():
            return candidate
    return None


def collect_local_spend() -> UsageRecord:
    data_dir = _find_data_dir()
    if data_dir is None:
        return error_record(
            "opencode_keys", "spend",
            "could not find opencode data dir; set OPENCODE_DATA_DIR explicitly",
        )

    total_cost = 0.0
    found_any = False
    for path in data_dir.rglob("*.json"):
        try:
            payload = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        records = payload if isinstance(payload, list) else [payload]
        for record in records:
            if not isinstance(record, dict):
                continue
            cost = record.get("cost")
            if isinstance(cost, (int, float)):
                total_cost += float(cost)
                found_any = True

    if not found_any:
        return error_record(
            "opencode_keys", "spend",
            f"no cost data found under {data_dir}; opencode's on-disk format may have changed",
        )

    return UsageRecord(
        source="opencode_keys",
        kind="spend",
        checked_at=now_iso(),
        ok=True,
        amount_usd=round(total_cost, 4),
    )


def collect_go_subscription(usage_url: str = DEFAULT_GO_USAGE_URL,
                             pct_selector: str = "[data-testid='usage-percent']",
                             reset_selector: str = "[data-testid='usage-reset']") -> UsageRecord:
    session_json = get_secret("opencode_web_session")
    if not session_json:
        return error_record("opencode_go", "subscription",
                             "no stored session; run: python3 auth/capture_session.py opencode")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return error_record("opencode_go", "subscription", "playwright not installed")

    storage_state = json.loads(session_json)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(storage_state=storage_state)
            page = context.new_page()
            page.goto(usage_url, wait_until="networkidle")

            if "/login" in page.url:
                browser.close()
                return error_record("opencode_go", "subscription",
                                     "session expired; re-run: python3 auth/capture_session.py opencode")

            pct_text = page.locator(pct_selector).first.inner_text(timeout=5000)
            reset_text = page.locator(reset_selector).first.inner_text(timeout=5000)
            browser.close()
    except Exception as exc:
        return error_record("opencode_go", "subscription", f"scrape failed: {exc}")

    pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", pct_text)
    if not pct_match:
        return error_record("opencode_go", "subscription", f"could not parse percentage from: {pct_text!r}")

    return UsageRecord(
        source="opencode_go",
        kind="subscription",
        checked_at=now_iso(),
        ok=True,
        used_pct=float(pct_match.group(1)),
        resets_at=reset_text.strip(),
    )
