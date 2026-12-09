"""Usage, cost and time-saved tracking. In memory; the history weeks are seeded sample data and labelled so."""
from __future__ import annotations

# Assumptions, shown on the page next to every figure that depends on them.
MANUAL_MINUTES = 18.0
REVIEW_MINUTES = 2.0
USD_PER_1K_TOKENS = 0.002

SEEDED = [("week 1", 3, 22, 14), ("week 2", 5, 61, 47), ("week 3", 6, 118, 99), ("week 4", 7, 164, 143), ("week 5", 7, 181, 165), ("week 6", 8, 197, 182)]


class Usage:
    def __init__(self) -> None:
        self.runs = self.sent = self.blocked = self.tokens = 0

    def report(self) -> dict:
        def hours(sent: int) -> float:
            return round(sent * (MANUAL_MINUTES - REVIEW_MINUTES) / 60, 1)

        return {
            "assumptions": {"manual_minutes_per_note": MANUAL_MINUTES, "review_minutes_per_note": REVIEW_MINUTES, "usd_per_1k_tokens": USD_PER_1K_TOKENS},
            "seeded_history": [{"week": w, "active_users": u, "runs": r, "sent": s, "hours_saved": hours(s)} for w, u, r, s in SEEDED],
            "live": {"runs": self.runs, "sent": self.sent, "blocked": self.blocked, "tokens_est": self.tokens, "cost_usd_est": round(self.tokens / 1000 * USD_PER_1K_TOKENS, 5), "hours_saved": hours(self.sent)},
        }
