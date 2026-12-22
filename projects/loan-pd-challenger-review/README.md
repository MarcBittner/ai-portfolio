# Loan PD challenger review

An unsecured personal lender approves borrowers who often have thin credit files. A new probability-of-default model looks better on paper. This app shows what it has to prove before it can replace the current one: better ranking on months it never saw, calibrated probabilities, fair-lending testing, and a run in shadow where it decides nothing.

Live: https://loan-pd-challenger-review-demo.tanglement.dev (every borrower is synthetic)

![screenshot](docs/screenshot.png)

## Try it (about 3 minutes)

1. Challenger A adds bank cash-flow features. At the same target bad rate it approves more applicants, including more with thin files, and passes the gate.
2. Press **B**. It adds a ZIP income index, ranks risk slightly better and is held: the index stands in for a protected class and the adverse impact ratio falls below 0.80.
3. Read the swap set: who each model approves that the other declines, and how those loans performed.
4. Run the shadow batch.
5. Score an applicant. Each decline carries its main reasons.
6. Check the vintage report (with its SQL), the drift table and the review memo.

## What it covers

- Probability of default: logistic scorecard champion, LightGBM challengers with monotone constraints, Platt calibration.
- Validation: out-of-time Gini, KS, AUC, Brier, calibration by decile, population stability index.
- Fair lending: the protected attribute is never an input and is used only to test outcomes.
- Portfolio reporting: quarterly delinquency and charge-off by vintage, in SQL.
- Governance: a written gate in code and a memo that states what is not modelled.

## Limits

The data is generated, so the numbers show how the review works and say nothing about real borrowers. Reject inference is not modelled. The thresholds are illustrative, not legal advice.

## Run it

```
pip install -e ".[dev]"
uvicorn pd_review.api:app --port 8080
pytest -q
```

## Technical details

- Python, FastAPI, NumPy, scikit-learn, LightGBM, SQLite. No language model is used.
- `python -m pd_review.build` trains the models and writes `artifacts/`; the Docker image does this at build time.
- Splits are by origination month: 15 months train, 4 calibrate, 5 test.
