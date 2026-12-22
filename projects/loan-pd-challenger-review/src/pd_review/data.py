"""Synthetic unsecured personal loans. No real borrower, lender or bureau data."""

import numpy as np

MONTHS = [f"{2023 + m // 12}-{m % 12 + 1:02d}" for m in range(24)]
TRAIN_END, VALID_END = 15, 19

FEATURES = ["bureau_score", "thin_file", "monthly_income", "dti", "revolving_util", "inquiries_6m",
            "avg_balance", "nsf_90d", "income_volatility", "loan_amount", "term_months"]
MONOTONE = {"bureau_score": -1, "dti": 1, "revolving_util": 1, "inquiries_6m": 1, "avg_balance": -1, "nsf_90d": 1, "income_volatility": 1}


def generate(n: int = 36000, seed: int = 11) -> dict[str, np.ndarray]:
    r = np.random.default_rng(seed)
    month = np.sort(r.integers(0, 24, n))
    group = (r.random(n) < 0.3).astype(int)  # protected class: used only for testing, never as a feature
    thin = (r.random(n) < 0.18 + 0.10 * group).astype(int)
    stability = r.normal(0, 1, n)
    score = np.clip(668 + 48 * stability + r.normal(0, 42, n) - 12 * group, 450, 840)
    score = np.where(thin == 1, np.nan, np.round(score))
    income = np.round(np.exp(r.normal(8.1, 0.38, n) + 0.08 * stability), -1)
    dti = np.clip(r.normal(0.34, 0.11, n) - 0.025 * stability, 0.02, 0.75)
    util = np.clip(r.beta(2.2, 2.4, n) - 0.07 * stability, 0, 1)
    inq = r.poisson(np.clip(1.1 - 0.35 * stability, 0.15, 4))
    balance = np.round(np.exp(r.normal(6.4, 0.75, n) + 0.45 * stability), 0)
    nsf = r.poisson(np.clip(0.45 - 0.33 * stability, 0.03, 3))
    vol = np.clip(r.normal(0.22, 0.09, n) - 0.035 * stability + 0.02 * (month >= VALID_END), 0.01, 0.8)
    amount = np.round(np.clip(r.normal(4200, 1900, n), 500, 12000), -2)
    term = r.choice([12, 24, 36, 48], n, p=[0.2, 0.4, 0.3, 0.1])
    zip_index = np.round(100 - 21 * group + r.normal(0, 8, n) + 3 * stability, 1)

    fico = np.where(thin == 1, 650, np.nan_to_num(score))
    logit = (-2.55 - 0.0085 * (fico - 668) + 1.9 * (dti - 0.34) + 0.8 * (util - 0.45) + 0.13 * inq
             - 0.42 * (np.log(balance) - 6.4) + 0.38 * nsf + 2.6 * (vol - 0.22) + 0.55 * np.clip(nsf - 1, 0, None) * (util > 0.6)
             + 0.011 * (term - 24) + 0.00004 * (amount - 4200) - 0.028 * (zip_index - 94) + 0.06 * (month >= VALID_END) + r.normal(0, 0.25, n))
    default = (r.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    return {"month": month, "group": group, "bureau_score": score, "thin_file": thin, "monthly_income": income, "dti": np.round(dti, 3),
            "revolving_util": np.round(util, 3), "inquiries_6m": inq, "avg_balance": balance, "nsf_90d": nsf,
            "income_volatility": np.round(vol, 3), "loan_amount": amount, "term_months": term, "zip_income_index": zip_index, "default_12m": default}
