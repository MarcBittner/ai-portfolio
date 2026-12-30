"""From a prediction to a decision about the licence fee."""

from __future__ import annotations

import random
from functools import lru_cache

from . import checks, model
from .data import CATEGORIES, history

BUY, HAGGLE, PASS = "license", "offer less", "pass"


@lru_cache(maxsize=1)
def state() -> dict:
    raw = history()
    kept, report = checks.clean(raw)
    cut = int(len(kept) * (1 - model.TEST_SHARE))
    train, test = kept[:cut], kept[cut:]
    first_test_day = test[0]["day"]
    unchecked = [r for r in raw if r["day"] < first_test_day and r["views"] and r["views"] > 0]
    return {
        "raw_rows": len(raw),
        "kept_rows": len(kept),
        "report": report,
        "checked": model.evaluate(train, test),
        "unchecked": model.evaluate(unchecked, test),
        "model": model.fit(kept),
        "unchecked_model": model.fit([r for r in raw if r["views"] and r["views"] > 0]),
    }


def decide(clip: dict, rpm: float, m: dict | None = None) -> dict:
    out = model.predict(m or state()["model"], clip)
    revenue = {k: round(out[k] * rpm / 1000) for k in ("low", "views", "high")}
    fee = clip["fee"]
    if revenue["views"] >= fee:
        verdict, why = BUY, "Even the low end of the range covers the fee."
    elif revenue["views"] >= fee:
        verdict, why = HAGGLE, f"The middle estimate covers the fee but the low end does not. Offer ${revenue['low']:,} or less to be safe."
    else:
        verdict, why = PASS, f"The middle estimate earns ${revenue['views']:,}, under the fee asked."
    return {**out, "revenue": revenue, "fee": fee, "verdict": verdict, "why": why}


def queue(rpm: float, seed: int = 26, n: int = 12) -> list[dict]:
    r = random.Random(seed)
    rows = []
    for i in range(n):
        followers = int(10 ** r.uniform(2.5, 5.2))
        clip = {
            "id": f"Q{i + 1:02d}",
            "category": r.choice(list(CATEGORIES)),
            "seconds": r.randint(10, 150),
            "vertical": int(r.random() < 0.6),
            "followers": followers,
            "early_shares": int(followers**0.3 * 10 ** r.uniform(0.6, 2.0)),
            "fee": r.choice([10, 25, 50, 100, 200, 350]),
        }
        rows.append({**clip, **decide(clip, rpm)})
    unchecked = state()["unchecked_model"]
    for row in rows:
        other = decide(row, rpm, unchecked)
        row["unchecked"] = {"verdict": other["verdict"], "views": other["views"]}
    return sorted(rows, key=lambda c: -(c["revenue"]["views"] - c["fee"]))
