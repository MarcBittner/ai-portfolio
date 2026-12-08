# Telemetry cardinality and budget desk

Metrics get expensive one label at a time, and the cheapest way to cut the bill is often to delete something that pages you.
This demo gives each tenant of a multi-tenant workflow service a series budget, lets a model propose pipeline rules, and has
code prove what each rule saves and what it would blind before a person approves it.

Live: https://telemetry-cardinality-budget-desk.demo.tanglement.ai

All data is synthetic and the prices are illustrative.

## Try it (3 minutes)

1. **Cardinality explosion** is loaded: a release added an execution id as a metric label. Press **Ask the advisor**.
2. Compare the model's proposal with the rule planner, open the collector config, enter your name and **Approve**.
3. Press **Try a rule that blinds the pager**. The gate refuses it and shows which burn-rate alerts could no longer fire.
4. Read the incident replay and press **Draft the leader summary**.
5. Pick **Customer wants per-execution charts**. No safe rule set fits the budget, and the desk says so.
6. Run the eval.

## Why it is built this way

- **The model proposes, code decides.** Savings are counted from the series themselves, never taken from the model.
- **Everything that reads a metric is written down.** Pages, tickets, customer dashboards and capacity reviews declare
  the labels, buckets and days they need. A rule that takes one away is blocked.
- **Tenant identity cannot be aggregated away.** Budgets, cost and customer views all depend on it.
- **The model can be down.** The rule planner and every check run without it, and the page says which model answered.
- **The summary cannot invent numbers.** A reply with a figure that is not in the incident facts is replaced by a template.

## Run it

```
pip install -e ".[dev]"
uvicorn cardbudget.api:app --port 8080
python -m cardbudget.evaluate
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to turn the model on.

## Technical details

| Part | File |
|---|---|
| Synthetic fleet: four namespaces, six metrics, every series enumerated (1 stands for 100) | `src/cardbudget/fleet.py` |
| Rule forms, gate, series count, price, OpenTelemetry Collector and Prometheus config | `src/cardbudget/rules.py` |
| No-model planner: greedy over safe rules by measured saving | `src/cardbudget/planner.py` |
| Multiwindow multi-burn-rate alerts (SRE Workbook, chapter 5), 99.9% SLO | `src/cardbudget/slo.py` |
| Model calls and reply parsing | `src/cardbudget/llm.py` |
| Approval bound to a hash of the reviewed rules, hash-chained audit | `src/cardbudget/service.py` |
| Eval: safe and unsafe rules, usable and unusable replies, three planner scenarios | `src/cardbudget/evaluate.py` |

Limits: the audit log is in memory; the generated config is illustrative and has not been run against a collector; the
eval scores the code around the model, not the model; the planner is greedy, not optimal.
