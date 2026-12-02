"""Time helpers. Every business date in the engine is an Asia/Kolkata calendar date."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_ist() -> datetime:
    return now_utc().astimezone(IST)


def today_ist(now: datetime | None = None) -> date:
    return (now or now_utc()).astimezone(IST).date()


def yesterday_ist(now: datetime | None = None) -> date:
    return today_ist(now) - timedelta(days=1)


def iso(dt: datetime | None = None) -> str:
    return (dt or now_utc()).astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_date(value: str) -> date:
    return date.fromisoformat(value)


def hours_since(epoch_seconds: float, now: datetime | None = None) -> float:
    ref = (now or now_utc()).timestamp()
    return max(0.0, (ref - float(epoch_seconds)) / 3600.0)
