"""Four invented models from four kinds of business, drawn from fixed seeds. The true cause is known to the code only."""
import csv
import io
from dataclasses import dataclass, field
from datetime import date
from functools import cache

import numpy as np

from .monitor import Log, sigmoid

TODAY = date(2026, 4, 27).toordinal()  # a Monday


@dataclass(frozen=True)
class Model:
    id: str
    name: str
    team: str
    cases: str
    outcomes: str
    window: int
    segment_by: str
    segments: dict[str, float]
    features: dict[str, float]
    base: float
    per_week: int
    typical_delay: float  # median days
    check_cost: int
    miss_cost: int
    check: str
    seed: int
    change_weeks: int = 0
    odds: dict[str, float] = field(default_factory=dict)  # what changed, per segment
    faster: float = 1.0


MODELS = [
    Model("disputes", "Trade disputes", "Resale marketplace", "trades", "disputes", 90, "payment method",
          {"Card": 0.55, "Bank transfer": 0.25, "Pay later": 0.20},
          {"price": 0.45, "seller_age": -0.5, "past_disputes": 0.6, "photo_count": -0.2}, -3.35, 900, 34,
          6, 90, "hold the payout and check", 11, 9, {"Pay later": 2.9}),
    Model("callbacks", "Repeat visits", "Field services", "jobs", "repeat visits", 30, "trade",
          {"Heating": 0.45, "Cooling": 0.30, "Plumbing": 0.25},
          {"unit_age": 0.5, "job_hours": 0.3, "technician_years": -0.4}, -2.3, 420, 12,
          25, 180, "send a senior technician", 23, 9, {"Heating": 1.65, "Cooling": 1.65, "Plumbing": 1.65}),
    Model("fraud", "Fraud reports", "Card payments", "payments", "fraud reports", 60, "channel",
          {"In store": 0.4, "Online": 0.45, "Phone order": 0.15},
          {"amount": 0.55, "distance_from_home": 0.5, "card_age": -0.35}, -3.5, 1000, 24,
          4, 70, "ask the card holder", 37, 8, {}, 0.45),
    Model("claims", "Early claims", "Motor insurance", "policies", "claims in the first 90 days", 90, "sales channel",
          {"Broker": 0.5, "Website": 0.35, "Partner": 0.15},
          {"driver_age": -0.4, "vehicle_power": 0.35, "prior_claims": 0.5}, -2.9, 600, 40,
          15, 210, "review before renewal", 47),
]
BY_ID = {m.id: m for m in MODELS}


def _delays(rng, n, median, window):
    out = np.rint(np.exp(rng.normal(np.log(median), 0.65, n))).astype(int)
    while (late := out > window).any():
        out[late] = np.rint(np.exp(rng.normal(np.log(median[late]), 0.65))).astype(int)
    return np.maximum(out, 1)


@cache
def load(model_id):
    return draw(BY_ID[model_id])


def draw(m):
    rng = np.random.default_rng(m.seed)
    first = TODAY - 7 * 44 + 1
    # Long enough that waiting one window and then settling four more weeks still finds finished outcomes.
    last = TODAY + m.window + 28
    end = last + m.window
    days = np.arange(first, last + 1)
    day = np.sort(rng.choice(days, size=round(m.per_week / 7 * len(days))))
    n = len(day)
    segment = rng.choice(len(m.segments), size=n, p=list(m.segments.values()))
    x = rng.normal(size=(n, len(m.features)))
    lift = np.linspace(-0.25, 0.35, len(m.segments))[segment]
    risk = m.base + x @ np.array(list(m.features.values())) + lift
    score = sigmoid(risk + rng.normal(0, 0.05, n))
    changed = day > TODAY - 7 * m.change_weeks if m.change_weeks else np.zeros(n, dtype=bool)
    odds = np.array([m.odds.get(s, 1.0) for s in m.segments])[segment]
    hit = rng.random(n) < sigmoid(risk + np.where(changed, np.log(odds), 0))
    median = np.where(changed, m.typical_delay * m.faster, m.typical_delay)
    delay = np.where(hit, _delays(rng, n, median, m.window), -1)
    return Log(day=day, score=score.round(4), delay=delay, segment=segment, names=list(m.segments),
               x=x.round(3), features=list(m.features), finished_through=int(end))


def as_csv(model_id, through=TODAY):
    """The file as a team would export it today: nothing scored or filed later is in it."""
    log = load(model_id)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["case_date", "score", "outcome_date", "segment", *(f"x_{f}" for f in log.features)])
    for i in np.flatnonzero(log.day <= through):
        filed = log.day[i] + log.delay[i]
        shown = date.fromordinal(int(filed)).isoformat() if log.delay[i] >= 0 and filed <= through else ""
        w.writerow([date.fromordinal(int(log.day[i])).isoformat(), log.score[i], shown, log.names[log.segment[i]],
                    *log.x[i]])
    return out.getvalue()
