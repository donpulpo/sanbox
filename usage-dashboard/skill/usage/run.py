#!/usr/bin/env python3
"""Entry point for the /usage skill. Prints cached (or freshly refreshed)
usage data as a simple table for Claude to relay to the user."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_PATH = ROOT / "data" / "cache.json"


def main() -> None:
    if "--refresh" in sys.argv:
        subprocess.run([sys.executable, str(ROOT / "core" / "aggregate.py")], check=False)

    if not CACHE_PATH.exists():
        print("No cached data yet. Run with --refresh to pull live data from all sources.")
        return

    cache = json.loads(CACHE_PATH.read_text())
    print(f"Last checked: {cache['generated_at']}\n")
    print(f"{'Source':<14} {'Status':<10} Detail")
    for record in cache["records"]:
        if not record["ok"]:
            print(f"{record['source']:<14} {'ERROR':<10} {record['error']}")
        elif record["kind"] == "subscription":
            print(f"{record['source']:<14} {'OK':<10} {record['used_pct']:.0f}% used, resets {record['resets_at']}")
        elif record["kind"] == "balance":
            print(f"{record['source']:<14} {'OK':<10} ${record['amount_usd']:.2f} {record['currency']} remaining")
        elif record["kind"] == "spend":
            print(f"{record['source']:<14} {'OK':<10} ${record['amount_usd']:.2f} {record['currency']} spent this period")


if __name__ == "__main__":
    main()
