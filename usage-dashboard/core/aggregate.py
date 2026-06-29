#!/usr/bin/env python3
"""Runs all enabled collectors, normalizes results, persists a cache for the
skill to read, and (optionally) fires macOS notifications + flags pending
in-chat warnings for newly crossed thresholds.

Usage:
    python3 core/aggregate.py             # refresh cache, print summary, no OS notifications
    python3 core/aggregate.py --notify    # same, plus fire macOS notifications on new breaches
                                           # (this is what the launchd job calls)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.schema import UsageRecord, now_iso  # noqa: E402
from collectors import deepseek, claude_api, claude_web, opencode  # noqa: E402
from notify.macos_notify import notify  # noqa: E402

CACHE_PATH = ROOT / "data" / "cache.json"
ALERT_STATE_PATH = ROOT / "data" / "alert_state.json"
CONFIG_PATH = ROOT / "config.yaml"


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        sys.exit(f"Missing {CONFIG_PATH}. Copy config.example.yaml to config.yaml first.")
    return yaml.safe_load(CONFIG_PATH.read_text())


def run_collectors(config: dict) -> list[UsageRecord]:
    sources = config.get("sources", {})
    records: list[UsageRecord] = []

    if sources.get("deepseek", {}).get("enabled"):
        records.append(deepseek.collect())

    if sources.get("claude_api", {}).get("enabled"):
        records.append(claude_api.collect())

    cp = sources.get("claude_pro", {})
    if cp.get("enabled"):
        records.append(claude_web.collect(
            usage_url=cp.get("usage_url", claude_web.DEFAULT_USAGE_URL),
            pct_selector=cp.get("pct_selector", "[data-testid='usage-percent']"),
            reset_selector=cp.get("reset_selector", "[data-testid='usage-reset']"),
        ))

    if sources.get("opencode_keys", {}).get("enabled"):
        records.append(opencode.collect_local_spend())

    og = sources.get("opencode_go", {})
    if og.get("enabled"):
        records.append(opencode.collect_go_subscription(
            usage_url=og.get("usage_url", opencode.DEFAULT_GO_USAGE_URL),
            pct_selector=og.get("pct_selector", "[data-testid='usage-percent']"),
            reset_selector=og.get("reset_selector", "[data-testid='usage-reset']"),
        ))

    return records


def severity_for(record: UsageRecord, config: dict) -> str | None:
    """Returns "warn" | "critical" | None based on configured thresholds."""
    if not record.ok:
        return None

    warn_pct = config["thresholds"]["warn_pct"]
    critical_pct = config["thresholds"]["critical_pct"]
    budgets = config.get("budgets_usd", {})

    if record.kind == "subscription":
        pct = record.used_pct
    elif record.kind == "spend":
        budget = budgets.get(f"{record.source}_monthly")
        if not budget:
            return None
        pct = (record.amount_usd / budget) * 100
    elif record.kind == "balance":
        floor = budgets.get(f"{record.source}_balance_floor")
        if floor is None:
            return None
        if record.amount_usd <= floor:
            return "critical"
        if record.amount_usd <= floor * 2:
            return "warn"
        return None
    else:
        return None

    if pct is None:
        return None
    if pct >= critical_pct:
        return "critical"
    if pct >= warn_pct:
        return "warn"
    return None


def load_alert_state() -> dict:
    if ALERT_STATE_PATH.exists():
        return json.loads(ALERT_STATE_PATH.read_text())
    return {}


def save_alert_state(state: dict) -> None:
    ALERT_STATE_PATH.parent.mkdir(exist_ok=True)
    ALERT_STATE_PATH.write_text(json.dumps(state, indent=2))


def describe(record: UsageRecord) -> str:
    if not record.ok:
        return f"{record.source}: ERROR - {record.error}"
    if record.kind == "subscription":
        return f"{record.source}: {record.used_pct:.0f}% used, resets {record.resets_at}"
    if record.kind == "balance":
        return f"{record.source}: ${record.amount_usd:.2f} {record.currency} remaining"
    if record.kind == "spend":
        return f"{record.source}: ${record.amount_usd:.2f} {record.currency} spent this period"
    return f"{record.source}: {record.to_dict()}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--notify", action="store_true", help="fire macOS notifications on new threshold breaches")
    args = parser.parse_args()

    config = load_config()
    records = run_collectors(config)
    alert_state = load_alert_state()

    for record in records:
        severity = severity_for(record, config)
        prior = alert_state.get(record.source, {})
        prior_severity = prior.get("last_alerted_severity")

        if severity is not None and severity != prior_severity:
            alert_state[record.source] = {
                "last_alerted_severity": severity,
                "acknowledged_in_chat": False,
                "alerted_at": now_iso(),
            }
            if args.notify:
                notify(
                    title=f"AI usage: {record.source}",
                    message=describe(record),
                    subtitle=f"{severity.upper()} threshold",
                )
        elif severity is None and prior_severity is not None:
            alert_state[record.source] = {
                "last_alerted_severity": None,
                "acknowledged_in_chat": True,
            }

    save_alert_state(alert_state)

    CACHE_PATH.parent.mkdir(exist_ok=True)
    CACHE_PATH.write_text(json.dumps({
        "generated_at": now_iso(),
        "records": [r.to_dict() for r in records],
    }, indent=2))

    for record in records:
        print(describe(record))


if __name__ == "__main__":
    main()
