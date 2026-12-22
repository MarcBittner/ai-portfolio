# Subscriber churn and survival desk

![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)

A retention desk for a weekly-box subscription. A customer who stops ordering is usually a few skipped weeks away from cancelling, so this desk answers four questions in order: who is leaving soon, why, who an offer can actually change, and whether the model doing the predicting is still right.

**Live:** https://subscriber-churn-survival-desk-demo.tanglement.dev · customers and outcomes are invented.

![The desk: survival curve, lifecycle moves and the ten most at-risk subscribers](docs/screenshot.png)

## Try it (about three minutes)

1. **Where customers are heading.** The top of the page shows how many of 8,000 launch-cohort subscribers are still active by week, and the week-to-week moves between engaged, drifting, lapsing and churned.
2. **Who is at risk and why.** Press "Show the 10 most at-risk subscribers". Each row has a 4-week churn risk, the most likely reason (price, variety, delivery, life change; deal-page views and repeat meals give price and variety away), the measured effect of an offer on that person, and the action. Click a row for the 8-week survival curve and where the customer is likely to be in 4 weeks.
3. **Who is worth an offer.** Press "Run the incrementality check". Offers went to a random half of customers in week 8, so the two halves show what the offer really did. Offering everyone loses money; offering the 30% with the highest modelled uplift pays for itself. Price-driven cancellers respond; delivery-unhappy customers cancel more when they get an offer.
4. **Is the model still right.** Press "A new delivery carrier starts". Late boxes jump and now drive cancellations harder; the drift report and calibration check raise an alert. Press "Retrain and gate": a candidate is trained on the new traffic and ships only if it scores better on held-out customers. The registry records each decision. "Reset to the launch model" puts the demo back.

## Why it is built this way

- **Risk is not the same as worth acting on.** The riskiest customers include sure things and lost causes. Actions come from the uplift estimate, not from the risk score.
- **Reasons decide the response.** A price problem gets a value offer, a variety problem a menu refresh, a delivery problem a make-good, a life change a pause instead of a cancel.
- **The experiment is the check.** Uplift is judged against the randomized holdout, not against the model's own opinion.
- **Models are monitored like services.** Population stability on each feature, calibration of predicted against actual churn, and a promotion gate with a registry.

## Technical details

Python 3.11, FastAPI, numpy, scikit-learn; plain HTML/JS front end. `data.py` generates a seeded weekly panel (hidden churn reason, hidden offer effects, a randomized offer in week 8, a carrier-change scenario). `models.py`: discrete-time hazard model (logistic, person-week rows) for survival curves and Kaplan-Meier; a direct 4-week churn classifier; a lifecycle-state Markov chain (engaged / drifting / lapsing / churned) estimated from observed weekly transitions and projected with matrix powers; a reason classifier trained on exit reasons; a two-model (T-learner) uplift estimate with gradient boosting trained on the randomized offer; population stability index drift report. `service.py`: next-best-action policy (segments: persuadable, sure thing, lost cause, sleeping dog; an offer is sent only when uplift times margin beats its cost), the incrementality comparison, the registry and the retrain gate (Brier must improve with AUC not worse by more than 0.01). Models train at startup in about ten seconds. `GET /health`, `$PORT`. Tests: `pytest`.

Run it locally:

```sh
docker build -t churndesk . && docker run --rm -p 8080:8080 churndesk
```
