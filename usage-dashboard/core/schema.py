"""Normalized usage record shared by all collectors."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Optional


@dataclass
class UsageRecord:
    source: str                      # "claude_pro" | "claude_api" | "deepseek" | "opencode_go" | "opencode_keys"
    kind: str                        # "subscription" | "balance" | "spend"
    checked_at: str                  # ISO 8601 UTC
    ok: bool                         # False if the collector failed (auth expired, network, parse error)
    error: Optional[str] = None

    # subscription fields (used when kind == "subscription")
    used_pct: Optional[float] = None
    resets_at: Optional[str] = None

    # balance/spend fields (used when kind in {"balance", "spend"})
    amount_usd: Optional[float] = None
    currency: str = "USD"
    period_start: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def error_record(source: str, kind: str, error: str) -> UsageRecord:
    return UsageRecord(source=source, kind=kind, checked_at=now_iso(), ok=False, error=error)
