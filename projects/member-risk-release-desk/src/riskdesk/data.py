"""Invented members and claims, and the DuckDB SQL that turns them into model datasets."""

from dataclasses import dataclass

import duckdb
import numpy as np

INDEX_DAY = 365
TRAIN_MEMBERS = 12000
MONTH_MEMBERS = 6000
MONTHS = ["2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05"]


@dataclass(frozen=True)
class Spec:
    key: str
    name: str
    outcome: str
    outreach: str
    window_days: int
    claim_kind: str
    label_if_present: bool
    base: float
    capacity: float
    floor: float


SPECS = {
    s.key: s
    for s in [
        Spec("readmit", "Hospital admission risk", "an inpatient admission in the next 90 days", "a nurse care manager call",
             90, "inpatient", True, -2.9, 0.10, 0.70),
        Spec("er", "Repeat emergency room use", "an emergency room visit in the next 90 days", "a primary care scheduling call",
             90, "er", True, -2.2, 0.15, 0.67),
        Spec("caregap", "Missed follow-up care", "no primary care visit in the next 180 days", "a care gap reminder",
             180, "primary", False, -0.9, 0.20, 0.66),
    ]
}

FEATURES = ["age", "rural", "spanish", "months_enrolled", "er_visits_12m", "er_visits_90d", "admits_12m", "pcp_visits_12m",
            "rx_fills_90d", "paid_12m"]

LEAKY_FEATURE = "visits_around_index"

FEATURE_SQL = f"""
SELECT m.cohort, m.member_id, m.age, m.rural, m.spanish, m.months_enrolled,
  count(*) FILTER (WHERE c.kind = 'er' AND c.day < {INDEX_DAY}) AS er_visits_12m,
  count(*) FILTER (WHERE c.kind = 'er' AND c.day >= {INDEX_DAY - 90} AND c.day < {INDEX_DAY}) AS er_visits_90d,
  count(*) FILTER (WHERE c.kind = 'inpatient' AND c.day < {INDEX_DAY}) AS admits_12m,
  count(*) FILTER (WHERE c.kind = 'primary' AND c.day < {INDEX_DAY}) AS pcp_visits_12m,
  count(*) FILTER (WHERE c.kind = 'pharmacy' AND c.day >= {INDEX_DAY - 90} AND c.day < {INDEX_DAY}) AS rx_fills_90d,
  coalesce(sum(c.paid) FILTER (WHERE c.day < {INDEX_DAY}), 0) AS paid_12m{{extra}}
FROM members m LEFT JOIN {{claims}} c USING (cohort, member_id)
GROUP BY ALL ORDER BY m.cohort, m.member_id
"""

LEAKY_SQL = ",\n  count(c.day) FILTER (WHERE c.day >= 335) AS visits_around_index"


def feature_sql(leaky: bool, claims: str = "claims") -> str:
    return FEATURE_SQL.format(extra=LEAKY_SQL if leaky else "", claims=claims).strip()


def _cohort(rng, cohort: int, n: int, shift: str):
    age = np.clip(rng.normal(44, 17, n), 18, 90).astype(int)
    if shift == "new_county":
        newcomers = rng.random(n) < 0.45
        age = np.where(newcomers, np.clip(rng.normal(27, 6, n), 18, 45).astype(int), age)
    rural = (rng.random(n) < (0.55 if shift == "new_county" else 0.28)).astype(int)
    spanish = (rng.random(n) < 0.17).astype(int)
    months = rng.integers(3, 37, n)
    frailty = rng.normal(0, 1, n) + (age - 44) / 40
    avoid = rng.normal(0, 1, n) + 0.2 * rural
    rate = {
        "er": np.exp(-0.5 + 0.75 * frailty + 0.3 * avoid),
        "inpatient": np.exp(-1.9 + 0.95 * frailty),
        "primary": np.exp(0.9 + 0.25 * frailty - 0.75 * avoid),
        "pharmacy": np.exp(1.5 + 0.6 * frailty - 0.25 * avoid),
    }
    cost = {"er": 900, "inpatient": 9000, "primary": 140, "pharmacy": 60}
    rows = []
    ids = np.arange(n)
    for kind, lam in rate.items():
        for start, end in ((0, INDEX_DAY), (INDEX_DAY, INDEX_DAY + 180)):
            counts = rng.poisson(lam * (end - start) / 365)
            who = np.repeat(ids, counts)
            day = rng.integers(start, end, who.size)
            if start >= INDEX_DAY:
                continue
            rows.append((who, day, np.full(who.size, kind, dtype=object), rng.gamma(2.0, cost[kind] / 2, who.size).round(2)))
    signal = {
        "readmit": 1.15 * frailty + 0.015 * (age - 44),
        "er": 0.95 * frailty + 0.55 * avoid,
        "caregap": 1.1 * avoid - 0.35 * frailty - 0.012 * (age - 44),
    }
    for key, spec in SPECS.items():
        p = 1 / (1 + np.exp(-(spec.base + signal[key])))
        happens = rng.random(n) < p
        has_claim = happens if spec.label_if_present else ~happens
        who = ids[has_claim]
        day = rng.integers(INDEX_DAY, INDEX_DAY + spec.window_days, who.size)
        paid = rng.gamma(2.0, cost[spec.claim_kind] / 2, who.size).round(2)
        rows.append((who, day, np.full(who.size, spec.claim_kind, dtype=object), paid))
    who, day, kind, paid = (np.concatenate([r[i] for r in rows]) for i in range(4))
    if shift == "er_coding":
        lost = (kind == "er") & (day < INDEX_DAY) & (rng.random(who.size) < 0.85)
        kind = np.where(lost, "telehealth", kind).astype(object)
    members = {"cohort": np.full(n, cohort), "member_id": ids, "age": age, "rural": rural, "spanish": spanish, "months_enrolled": months}
    claims = {"cohort": np.full(who.size, cohort), "member_id": who, "day": day, "kind": kind.astype(str), "paid": paid}
    return members, claims


class Warehouse:
    """One DuckDB database: cohort 0 is the training population, 1..6 are the monthly scoring populations."""

    SHIFTS = {5: "er_coding", 6: "new_county"}

    def __init__(self, train_members: int = TRAIN_MEMBERS, month_members: int = MONTH_MEMBERS, seed: int = 11):
        rng = np.random.default_rng(seed)
        parts = [_cohort(rng, 0, train_members, "")]
        parts += [_cohort(rng, i, month_members, self.SHIFTS.get(i, "")) for i in range(1, len(MONTHS) + 1)]
        members = {k: np.concatenate([p[0][k] for p in parts]) for k in parts[0][0]}
        claims = {k: np.concatenate([p[1][k] for p in parts]) for k in parts[0][1]}
        self.db = duckdb.connect(config={"threads": 1, "memory_limit": "160MB"})
        for name, cols in (("members", members), ("claims", claims)):
            self.db.register("src", cols)
            self.db.execute(f"CREATE TABLE {name} AS SELECT * FROM src")
            self.db.unregister("src")
        self.db.execute(f"CREATE VIEW claims_known AS SELECT * FROM claims WHERE day < {INDEX_DAY}")
        self.counts = {"members": len(members["member_id"]), "claims": len(claims["day"])}
        self.plain = self.db.execute(feature_sql(False)).fetchnumpy()
        self.leaky = self.db.execute(feature_sql(True)).fetchnumpy()
        self.labels = {}
        for key, spec in SPECS.items():
            test = ">" if spec.label_if_present else "="
            sql = f"""SELECT count(c.day) {test} 0 AS y FROM members m LEFT JOIN claims c
                ON c.cohort = m.cohort AND c.member_id = m.member_id AND c.kind = '{spec.claim_kind}'
                AND c.day >= {INDEX_DAY} AND c.day < {INDEX_DAY + spec.window_days}
                GROUP BY m.cohort, m.member_id ORDER BY m.cohort, m.member_id"""
            self.labels[key] = self.db.execute(sql).fetchnumpy()["y"].astype(int)

    def frame(self, cohort: int, leaky: bool = False):
        source = self.leaky if leaky else self.plain
        mask = source["cohort"] == cohort
        names = FEATURES + ([LEAKY_FEATURE] if leaky else [])
        return np.column_stack([np.asarray(source[n][mask], dtype=float) for n in names]), names, mask

    def leaking_columns(self, leaky: bool) -> list[str]:
        """Rebuild the features from claims dated before the index day only; a column that changes used the future."""
        full = self.leaky if leaky else self.plain
        known = self.db.execute(feature_sql(leaky, claims="claims_known")).fetchnumpy()
        return [c for c in full if c not in ("cohort", "member_id") and not np.array_equal(full[c], known[c])]
