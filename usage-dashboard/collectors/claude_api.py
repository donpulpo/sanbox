"""Anthropic API (console/pay-as-you-go) spend collector.

Uses Anthropic's organization-level Usage & Cost Admin API:
https://docs.anthropic.com/en/api/admin-api/usage-cost/get-cost-report

This requires an *Admin* API key (Console -> Settings -> Admin API keys),
not a regular `sk-ant-...` key used for chat completions. If you only have
a regular key, this collector will fail with a clear 403/permission error --
that's expected, not a bug; you'd need to generate an admin key as the org
owner to enable this one.

NEEDS VERIFICATION: the admin usage/cost API is in active development on
Anthropic's side, so exact query params and response shape may drift.
Check the docs link above if this starts returning unexpected shapes.
"""
import os
from datetime import datetime, timezone

import requests

from core.schema import UsageRecord, now_iso, error_record

COST_REPORT_URL = "https://api.anthropic.com/v1/organizations/cost_report"
ANTHROPIC_VERSION = "2023-06-01"


def _month_start_iso() -> str:
    now = datetime.now(timezone.utc)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()


def collect() -> UsageRecord:
    admin_key = os.environ.get("ANTHROPIC_ADMIN_API_KEY")
    if not admin_key:
        return error_record("claude_api", "spend", "ANTHROPIC_ADMIN_API_KEY not set (needs an Admin-role key)")

    period_start = _month_start_iso()

    try:
        resp = requests.get(
            COST_REPORT_URL,
            headers={
                "x-api-key": admin_key,
                "anthropic-version": ANTHROPIC_VERSION,
            },
            params={
                "starting_at": period_start,
                "bucket_width": "1d",
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "?"
        hint = " (key likely lacks Admin role)" if status == 403 else ""
        return error_record("claude_api", "spend", f"HTTP {status} from cost_report{hint}: {exc}")
    except requests.RequestException as exc:
        return error_record("claude_api", "spend", f"request failed: {exc}")
    except ValueError as exc:
        return error_record("claude_api", "spend", f"could not parse response: {exc}")

    total = 0.0
    try:
        for bucket in data.get("data", []):
            for result in bucket.get("results", []):
                amount = result.get("amount")
                if amount is not None:
                    total += float(amount)
    except (TypeError, ValueError) as exc:
        return error_record("claude_api", "spend", f"unexpected response shape: {exc}")

    return UsageRecord(
        source="claude_api",
        kind="spend",
        checked_at=now_iso(),
        ok=True,
        amount_usd=round(total, 4),
        period_start=period_start,
    )
