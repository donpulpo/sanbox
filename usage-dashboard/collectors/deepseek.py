"""DeepSeek balance collector.

DeepSeek is pay-as-you-go (no subscription window), so the only meaningful
signal is remaining prepaid balance via their account balance endpoint.
Docs: https://api-docs.deepseek.com/api/get-user-balance
"""
import os
import requests

from core.schema import UsageRecord, now_iso, error_record

BALANCE_URL = "https://api.deepseek.com/user/balance"


def collect() -> UsageRecord:
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        return error_record("deepseek", "balance", "DEEPSEEK_API_KEY not set")

    try:
        resp = requests.get(
            BALANCE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        return error_record("deepseek", "balance", f"request failed: {exc}")
    except ValueError as exc:
        return error_record("deepseek", "balance", f"could not parse response: {exc}")

    infos = data.get("balance_infos") or []
    if not infos:
        return error_record("deepseek", "balance", f"unexpected response shape: {data}")

    info = infos[0]
    try:
        amount = float(info["total_balance"])
    except (KeyError, TypeError, ValueError) as exc:
        return error_record("deepseek", "balance", f"could not read total_balance: {exc}")

    return UsageRecord(
        source="deepseek",
        kind="balance",
        checked_at=now_iso(),
        ok=True,
        amount_usd=amount,
        currency=info.get("currency", "USD"),
    )
