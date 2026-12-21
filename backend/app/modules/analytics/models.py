"""Privacy-preserving product analytics: anonymous daily counts per event.

No user id, IP address, cookie, device data or content is recorded. Several rows may exist for the same
(day, event) — they are summed when read — which avoids write conflicts without a unique constraint.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import Date, Index, Integer, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.core.database import Base, UUIDPk

# Only these actions are counted; everything else (logins, admin changes, ...) is not analytics.
TRACKED = {
    "auth.register", "resume.created", "resume.exported", "resume.tailored", "import.created",
    "import.confirmed", "jobmatch.analyzed", "cover_letter.created", "cover_letter.exported",
    "ai.action", "ai.suggestions_applied", "account.deleted",
}


class UsageCounter(UUIDPk, Base):
    __tablename__ = "usage_counters"
    __table_args__ = (Index("ix_usage_counters_day_event", "day", "event"),)

    day: Mapped[date] = mapped_column(Date, nullable=False)
    event: Mapped[str] = mapped_column(String(60), nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


def count_event(db: Session, event: str) -> None:
    from app.core.config import get_settings

    if event not in TRACKED or not get_settings().analytics_enabled:
        return
    today = datetime.now(timezone.utc).date()
    row = db.scalar(select(UsageCounter).where(UsageCounter.day == today, UsageCounter.event == event).limit(1))
    if row is None:
        db.add(UsageCounter(day=today, event=event, count=1))
    else:
        row.count += 1


def summary(db: Session, days: int = 30) -> dict:
    since = datetime.now(timezone.utc).date() - timedelta(days=days - 1)
    rows = db.execute(select(UsageCounter.day, UsageCounter.event, func.sum(UsageCounter.count))
                      .where(UsageCounter.day >= since)
                      .group_by(UsageCounter.day, UsageCounter.event)).all()
    totals: dict[str, int] = {}
    by_day: dict[str, dict[str, int]] = {}
    for d, e, n in rows:
        totals[e] = totals.get(e, 0) + int(n)
        by_day.setdefault(d.isoformat(), {})[e] = int(n)
    return {"days": days, "since": since.isoformat(), "totals": dict(sorted(totals.items())),
            "by_day": dict(sorted(by_day.items()))}
