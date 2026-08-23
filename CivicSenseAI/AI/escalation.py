"""
SLA & auto-escalation logic (novelty feature).

Every complaint gets an SLA deadline the moment it's created
(created_at + category's sla_hours). Any time complaints are read
(tracking page, admin dashboard), we lazily check: is it overdue and
still unresolved? If so, bump its priority one level and flag it as
escalated - no cron job needed for a hackathon build.
"""
from datetime import datetime, timedelta
from AI.config import CATEGORY_MAP, PRIORITY_LEVELS, UPVOTE_ESCALATION_STEP

DT_FMT = "%Y-%m-%d %H:%M:%S"


def sla_deadline(category: str, created_at: str) -> str:
    hours = CATEGORY_MAP.get(category, CATEGORY_MAP["Other"])["sla_hours"]
    created = datetime.strptime(created_at, DT_FMT)
    deadline = created + timedelta(hours=hours)
    return deadline.strftime(DT_FMT)


def bump_priority(current: str, steps: int = 1) -> str:
    idx = PRIORITY_LEVELS.index(current) if current in PRIORITY_LEVELS else 0
    return PRIORITY_LEVELS[min(idx + steps, len(PRIORITY_LEVELS) - 1)]


def check_escalation(complaint: dict) -> dict:
    """
    complaint: dict with sla_deadline, status, priority, upvotes, escalated
    Returns {escalated, persisted_priority, display_priority, seconds_remaining, overdue}.
    Does NOT mutate the DB - caller decides whether to persist changes.

    Two separate priority values on purpose:
      - persisted_priority: only ever bumped once, the first time a
        complaint is found overdue. Safe to write back to the DB.
      - display_priority: persisted_priority + a *transient* crowd-upvote
        bump, recomputed fresh every read from the raw upvote count so it
        never compounds across repeated reads.
    """
    now = datetime.now()
    deadline = datetime.strptime(complaint["sla_deadline"], DT_FMT)
    seconds_remaining = int((deadline - now).total_seconds())
    overdue = seconds_remaining < 0 and complaint["status"] != "Resolved"

    persisted_priority = complaint["priority"]
    escalated = bool(complaint.get("escalated"))

    if overdue and not escalated:
        persisted_priority = bump_priority(persisted_priority, 1)
        escalated = True

    # Crowd verification: every N upvotes bumps the *displayed* priority
    # one level, computed fresh each time (never written back to DB) so
    # re-reading the same complaint never double-applies the bump.
    upvotes = complaint.get("upvotes", 0)
    crowd_bumps = upvotes // UPVOTE_ESCALATION_STEP
    display_priority = bump_priority(persisted_priority, crowd_bumps) if crowd_bumps > 0 else persisted_priority

    return {
        "escalated": escalated,
        "persisted_priority": persisted_priority,
        "priority": display_priority,
        "seconds_remaining": seconds_remaining,
        "overdue": seconds_remaining < 0,
    }
