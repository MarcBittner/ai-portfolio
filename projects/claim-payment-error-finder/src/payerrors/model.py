"""Features, training and scoring. History features only ever use months before the claim's own month."""

from __future__ import annotations

import sqlite3
from collections import defaultdict

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from .data import TRAIN_END
from .sql import EDITS

# feature name: (words a reviewer reads, value for an unremarkable claim)
FEATURES = {
    "dup": ("Looks like a repeat of another claim", 0.0),
    "bundle": ("Billed beside a service that includes it", 0.0),
    "units": ("Units above the limit", 0.0),
    "rate": ("Paid above the contract rate", 0.0),
    "mod_59": ("Modifier 59 (separate service)", 0.0),
    "mod_76": ("Modifier 76 (repeat on purpose)", 0.0),
    "mod_22": ("Modifier 22 (extra work)", 0.0),
    "units_ratio": ("Units compared with usual", 1.0),
    "price_ratio": ("Price compared with contract", 1.0),
    "level5": ("Level 5 office visit", 0.0),
    "provider_level5": ("This provider's share of level 5 visits", 0.2),
    "provider_history": ("This provider's error rate in earlier audits", 0.03),
}


def build_features(con: sqlite3.Connection) -> tuple[list[str], np.ndarray]:
    flags = {key: {r[0] for r in con.execute(query)} for key, (_, query) in EDITS.items()}
    level5 = dict(con.execute("""
        SELECT provider_id, 1.0 * SUM(proc_code = 'OV-5') / COUNT(*) FROM claims
        WHERE proc_code IN ('OV-3', 'OV-5') GROUP BY provider_id"""))
    monthly = con.execute("""
        SELECT c.provider_id, c.month, COUNT(*), COUNT(a.claim_id) FROM claims c
        LEFT JOIN audit a USING (claim_id) GROUP BY c.provider_id, c.month ORDER BY c.month""").fetchall()
    seen: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    prior: dict[tuple[str, int], float] = {}
    for provider, month, claims, wrong in monthly:
        total, bad = seen[provider]
        prior[provider, month] = (bad + 1.0) / (total + 33.0)
        seen[provider] = [total + claims, bad + wrong]
    ids, rows = [], []
    query = """SELECT c.claim_id, c.month, c.provider_id, c.proc_code, c.modifier, c.units, c.paid, c.contract_rate, k.usual_units
               FROM claims c JOIN codes k USING (proc_code) ORDER BY c.claim_id"""
    for claim_id, month, provider, code, modifier, units, paid, rate, usual in con.execute(query):
        ids.append(claim_id)
        rows.append([
            *(float(claim_id in flags[key]) for key in EDITS),
            float(modifier == "59"), float(modifier == "76"), float(modifier == "22"),
            units / usual, paid / (units * rate), float(code == "OV-5"),
            level5.get(provider, 0.2), prior[provider, month],
        ])
    return ids, np.array(rows)


def train(x: np.ndarray, months: np.ndarray, labels: np.ndarray) -> HistGradientBoostingClassifier:
    fit = months <= TRAIN_END
    model = HistGradientBoostingClassifier(max_depth=4, max_iter=150, learning_rate=0.06, min_samples_leaf=40, random_state=1)
    model.fit(x[fit], labels[fit])
    return model


def reasons(model: HistGradientBoostingClassifier, row: np.ndarray, score: float) -> list[dict]:
    """How far the score would fall if one input looked unremarkable. Largest falls first."""
    names = list(FEATURES)
    changed = np.tile(row, (len(names), 1))
    for i, name in enumerate(names):
        changed[i, i] = FEATURES[name][1]
    without = model.predict_proba(changed)[:, 1]
    out = [{"factor": FEATURES[n][0], "points": round(100 * (score - w))} for n, w in zip(names, without, strict=True)]
    return sorted((r for r in out if r["points"] >= 2), key=lambda r: -r["points"])[:3]
