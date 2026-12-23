"""Invented home-energy projects. The hidden rule below is what the model has to recover."""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np

TODAY = date(2026, 6, 1)
STAGES = ["signed", "site survey", "design", "permit", "install scheduled"]
PRODUCTS = [("solar", 24000), ("solar and battery", 36000), ("heat pump", 15000)]
FINANCING = ["loan", "lease", "cash"]
COOLING_OFF_DAYS = 3
FIELDS = [
    "id", "region", "product", "financing", "value", "signed_on", "stage", "status", "closed_on", "close_day",
    "survey_reschedules", "financing_resubmits", "permit_wait_days", "days_since_contact", "savings_pct",
]


def generate(seed: int, n: int, first_id: int, start_ago: int, end_ago: int, shifted: bool = False) -> list[dict]:
    """`shifted` is a later period: permit offices slow down and a lender starts sending applications back."""
    r = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        signed = TODAY - timedelta(days=int(r.integers(end_ago, start_ago)))
        product, price = PRODUCTS[int(r.choice(3, p=[0.5, 0.3, 0.2]))]
        financing = FINANCING[int(r.choice(3, p=[0.55, 0.3, 0.15]))]
        reschedules = int(min(r.poisson(0.5), 4))
        resubmits = 0 if financing == "cash" else int(min(r.poisson(1.1 if shifted else 0.35), 4))
        permit_wait = int(r.gamma(4, 13 if shifted else 7))
        quiet = int(min(r.gamma(1.6, 6), 60))
        savings = float(np.clip(r.normal(14, 9), -8, 40))
        if shifted:
            z = -2.6 + 1.15 * resubmits + 0.035 * permit_wait + 0.012 * quiet - 0.02 * savings + 0.2 * reschedules
        else:
            z = -1.9 + 0.075 * quiet + 0.7 * reschedules + 0.012 * permit_wait - 0.07 * savings + 0.35 * resubmits
        cancelled = r.random() < 1 / (1 + np.exp(-z))
        early = bool(cancelled and r.random() < 0.12)
        duration = int(r.integers(1, COOLING_OFF_DAYS + 1)) if early else (
            int(r.integers(8, 60)) if cancelled else int(30 + permit_wait + 9 * reschedules + r.integers(0, 25))
        )
        rows.append(dict(zip(FIELDS, [
            f"P{first_id + i}", ["West", "Southwest", "Northeast", "Southeast"][int(r.integers(4))], product,
            financing, int(price * r.uniform(0.8, 1.25)), signed.isoformat(),
            "closed", "cancelled" if cancelled else "installed", (signed + timedelta(days=duration)).isoformat(),
            duration, reschedules, resubmits, permit_wait, quiet, round(savings, 1),
        ])))
        rows[-1]["stage"] = STAGES[int(min(duration // 18, 4))]
    return rows


def open_projects() -> list[dict]:
    rows = generate(31, 180, 9000, 70, 5)
    r = np.random.default_rng(32)
    for row in rows:
        row.update(status="open", closed_on=None, close_day=None, stage=STAGES[int(r.integers(5))])
    return rows


def history() -> list[dict]:
    return generate(11, 2400, 1000, 540, 210)


def recent() -> list[dict]:
    return generate(21, 900, 5000, 200, 100, shifted=True)


def partner_feed() -> list[dict]:
    good = generate(41, 40, 7000, 120, 40)
    good[3]["status"] = "on_hold"
    good[9]["closed_on"] = (date.fromisoformat(good[9]["signed_on"]) - timedelta(days=6)).isoformat()
    good[14]["financing"] = None
    good[22]["id"] = good[21]["id"]
    good[30]["value"] = -100
    good[35]["status"] = "on_hold"
    return good
