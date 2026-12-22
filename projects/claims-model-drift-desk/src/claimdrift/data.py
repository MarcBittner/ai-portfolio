"""Invented monthly claim batches. Each month carries one kind of trouble (or none)."""
import numpy as np

FEATURES = ["billed_amount", "prior_auth", "telehealth", "out_of_network", "diagnosis_count", "days_to_submit"]
TRAIN_MONTH = "2026-06"
MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]


def batch(month: str, n: int = 4000, repaired: bool = False) -> list[dict]:
    rng = np.random.default_rng(int(month.replace("-", "")))
    telehealth_share = 0.62 if month == "2026-08" else 0.18
    billed = rng.lognormal(6.4, 0.8, n)
    auth = rng.binomial(1, 0.70, n)
    tele = rng.binomial(1, telehealth_share, n)
    oon = rng.binomial(1, 0.14, n)
    dx = rng.poisson(2.2, n) + 1
    days = rng.gamma(2.0, 11.0, n)
    logit = (-2.6 + 2.6 * (1 - auth) + 1.7 * oon + 0.045 * (days - 22) + 0.35 * np.log(billed / 600) - 0.1 * dx)
    if month == "2026-10":
        # A payer policy change: telehealth claims are now denied, long filing delays no longer are.
        logit = -2.4 + 1.0 * (1 - auth) + 3.4 * tele + 0.6 * oon + 0.2 * np.log(billed / 600)
    denied = rng.binomial(1, 1 / (1 + np.exp(-logit)))
    prior_auth: list = [int(v) for v in auth]
    if month == "2026-09" and not repaired:
        # The upstream feed stopped sending the authorization flag for most claims.
        lost = rng.random(n) < 0.78
        prior_auth = [None if gone else v for v, gone in zip(prior_auth, lost, strict=True)]
    return [
        {"claim_id": f"{month}-{i:05d}", "month": month, "billed_amount": round(float(billed[i]), 2), "prior_auth": prior_auth[i],
         "telehealth": int(tele[i]), "out_of_network": int(oon[i]), "diagnosis_count": int(dx[i]),
         "days_to_submit": round(float(days[i]), 1), "denied": int(denied[i])}
        for i in range(n)
    ]
