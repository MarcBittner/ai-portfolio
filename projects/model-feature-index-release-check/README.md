# Model, Feature and Index Release Check

A tool for one question: may this model, its features and its search index go live together?

**Live demo: [model-feature-index-release-check.demo.tanglement.ai](https://model-feature-index-release-check.demo.tanglement.ai)**

A model predicts which clinics will buy in the next 60 days and a search finds account notes for an assistant.
Press **Start the guided tour**: it holds a release that fails all five checks, fixes it one part at a time, promotes it,
and then raises a drift alarm on a later month.

All accounts, notes, costs and timings are made up.

## Checks

| Check | Passes when |
|---|---|
| Training data is point-in-time | offline AUC is at most 0.05 above the AUC on what serving reads |
| Not worse than the model in use | live AUC is at least the serving version's |
| Online store matches training | at most 5% of rows differ by more than 1.0 in a feature |
| Search finds the right notes | recall@5 against exact search is 90% or more |
| Latency at peak | estimated p95 is 450 ms or less within the replica limit |

After promotion, a population stability index above 0.2 raises the drift alarm.

## What is real and what is not

The point-in-time join, the training, AUC, the inverted-file index, recall and the stability index are computed in the
request, in plain Python. The model is a logistic regression standing in for a deep one. Latency and cost come from an
M/M/c queue estimate with invented prices. There is no cloud service behind the demo.

## Run

```
pip install -e ".[dev]"
uvicorn relcheck.api:app --port 8080
pytest
```

State is kept in memory per browser tab and is lost on restart.
