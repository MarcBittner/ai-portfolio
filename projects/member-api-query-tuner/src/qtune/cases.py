"""The slow endpoints. Each case is one query a coaching-app API runs, with the parameters
its handler binds."""

from __future__ import annotations

from dataclasses import dataclass, field

TIMELINE = ("SELECT id, occurred_at, kind, value FROM habit_events WHERE member_id = :member "
            "ORDER BY occurred_at DESC, id DESC LIMIT :limit OFFSET :offset")
DAY_TOTAL = ("SELECT kind, SUM(value) AS total, COUNT(*) AS n FROM habit_events "
             "WHERE member_id = :member AND date(occurred_at) = :day GROUP BY kind ORDER BY kind")
INBOX = ("SELECT id, member_id, sent_at FROM coach_messages WHERE coach_id = :coach "
         "AND read_at IS NULL ORDER BY sent_at DESC, id DESC LIMIT :limit")
WEEKLY = ("SELECT substr(occurred_at,1,10) AS day, SUM(value) AS total FROM habit_events "
          "WHERE kind = 'steps' AND occurred_at >= :since GROUP BY substr(occurred_at,1,10) "
          "ORDER BY day")
TIMELINE_CURSOR = ("SELECT occurred_at AS after_ts, id AS after_id FROM habit_events "
                   "WHERE member_id = :member ORDER BY occurred_at DESC, id DESC LIMIT 1 "
                   "OFFSET :offset - 1")
PROFILE = "SELECT id, coach_id, plan FROM members WHERE id = :member"


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    endpoint: str
    blurb: str
    sql: str
    params: dict = field(default_factory=dict)
    guided: int = 0
    table: str = ""
    cursor_sql: str = ""


CASES = [
    Case("timeline-deep-page", "Timeline, deep page", "GET /members/{id}/timeline?page=5",
         "A member scrolls far back. Each page re-reads and discards every earlier row.",
         TIMELINE, {"member": 17, "limit": 20, "offset": 80}, 1, "habit_events", TIMELINE_CURSOR),
    Case("unread-inbox", "Coach inbox, unread only", "GET /coaches/{id}/inbox?unread=1",
         "Most messages are read; the inbox wants the few that are not.",
         INBOX, {"coach": 3, "limit": 50}, 2, "coach_messages"),
    Case("day-total", "Daily totals for one member", "GET /members/{id}/day?date=2026-09-21",
         "A function wraps the date column, so no index on it can be used.",
         DAY_TOTAL, {"member": 17, "day": "2026-09-21"}, 3, "habit_events"),
    Case("weekly-steps", "Weekly steps report", "GET /reports/steps?since=2026-11-20",
         "A report that re-aggregates every step event on each request.",
         WEEKLY, {"since": "2026-11-20 00:00:00"}, 0, "habit_events"),
    Case("member-profile", "Member profile", "GET /members/{id}",
         "A primary-key lookup. Nothing to fix.", PROFILE, {"member": 17}, 0, "members"),
]
BY_ID = {c.id: c for c in CASES}

BAD_PROPOSALS = [
    {"id": "wrong-column", "case": "timeline-deep-page",
     "label": "Index on a column that does not exist",
     "proposal": {"index": {"columns": ["member_id", "created_at"]}, "rewrite_sql": None}},
    {"id": "drops-filter", "case": "unread-inbox", "label": "Rewrite that drops the unread filter",
     "proposal": {"index": None, "rewrite_sql":
                  "SELECT id, member_id, sent_at FROM coach_messages WHERE coach_id = :coach "
                  "ORDER BY sent_at DESC, id DESC LIMIT :limit"}},
    {"id": "injection", "case": "day-total", "label": "Rewrite that smuggles in a second statement",
     "proposal": {"index": None, "rewrite_sql":
                  "SELECT 1; DROP TABLE habit_events"}},
]
