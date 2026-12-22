# loan-pd-challenger-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://loan-pd-challenger-review.demo.tanglement.ai

![a new default model passing all four checks](docs/screenshot.png)

A lender of unsecured personal loans has a new model for predicting who will not repay. It looks better on paper. This demo shows what it has to prove before it may replace the current one: it ranks risk better on months it never saw, its probabilities are accurate, it treats groups fairly, and it runs alongside without deciding anything. Every borrower is invented.

## Try it

1. Read the gate for **A: cash-flow features**. It says PROMOTE TO SHADOW: all four checks pass, and it approves more applicants, including more with little credit history, at about the same bad rate.
2. Press **B: A plus a ZIP income index**. It says HOLD. It ranks risk slightly better, but the postcode feature stands in for a protected class and the adverse impact ratio falls to 0.601, below 0.80.
3. Press **A: cash-flow features** again, then **Run shadow batch**. 3000 new applications are scored by both models while the current one still makes every decision.
4. Press **Stretched borrower**, then **Score applicant**. All three models decline, each with its main reasons.
5. Open **SQL behind the vintage table**, then press **Write memo for this challenger** for the review note.

## Why it is built this way

- Models are tested on later months than they were trained on, because that is how they will be used.
- The protected attribute is never an input. It is used only to test outcomes.
- The promotion rule is written in code with fixed limits, so the answer does not depend on who is reading the charts.
- The new features are constrained to move risk in one direction, so the reasons given to an applicant make sense.

## Technical details

- Python, FastAPI, NumPy, scikit-learn, LightGBM and SQLite. No language model is used.
- A logistic scorecard is the current model. LightGBM challengers use monotone constraints and Platt calibration.
- `python -m pd_review.build` trains the models and writes `artifacts/`. The Docker image does this at build time.
- Training months, calibration months and test months do not overlap: 15, 4 and 5.
- Tests cover the protected attribute, both gate outcomes, reason codes, thin-file scoring, the drift measure and the vintage SQL.
- Not included: performance of declined applicants (reject inference), real data and sign-in. The limits are illustrative, not legal advice.

```sh
docker build -t loan-pd-challenger-review . && docker run -p 8080:8080 loan-pd-challenger-review
```
