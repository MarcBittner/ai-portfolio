# ai-analyst-pilot-desk

Takes one pilot of an AI data analyst from the first discovery call to a technical yes.
Try it: https://ai-analyst-pilot-desk.demo.tanglement.ai (the partner and its data are made up).

It does three things:

- Turns call notes into requirements (launch blockers, compliance, scale, nice to have), each quoting the partner,
  each marked product, configuration, custom work or product gap, with the tradeoff written next to it.
- Answers business questions over a small warehouse through a dbt-style semantic layer, and says no when it should.
- Keeps one list of open questions, gaps and decisions, and withholds "technical yes" until the blocking ones are decided.

## Try it in three minutes

1. Click **Extract requirements**. The label under the button says whether a model or the offline rules answered.
2. Click **Revenue by region in Q3**. You see the answer, the plan and the SQL.
3. Click **What was gross margin by category?** It declines, because no cost data exists. Add it to the open list.
4. Click **Compare: free-form text-to-SQL** to see what you give up without a semantic layer.
5. Record a decision on each blocking item until the gate turns to technical yes, then open the integration spec.
6. Section 4 shows the labelled questions and their scores, offline and with the model.

## Run it

    pip install -e ".[dev]"
    uvicorn pilot_desk.api:app --app-dir src --port 8080
    python -m pilot_desk.evaluate     # exits 1 if the gate fails

Set `LLM_GATEWAY_URL` to an OpenAI-style endpoint to turn the model on. Without it everything runs on rules.

## Why it is built this way

An analyst that is usually right is not something a customer can rely on. So the model never writes the governed
answer: it picks a metric, a grouping and filters, and code checks them against the semantic layer and the words of
the question before writing the SQL. A pilot stalls on needs nobody wrote down, so the notes, the open list and the
gate sit in the same place as the analyst, and a question it cannot answer becomes an item on that list.

## Technical details

| Part | File | What it does |
|---|---|---|
| Warehouse | `warehouse.py` | Seeded SQLite, 3,000 orders; guard for model-written SQL (authorizer: reads only, no contact columns, step budget) |
| Semantic layer | `semantic.py` | Metrics, dimensions, periods, the list of things not modelled; SQL compiler with bound parameters; YAML export |
| Analyst | `analyst.py` | Policy refusals before the model; plan validation; rules fallback; raw text-to-SQL comparison |
| Discovery | `discovery.py` | Model extraction with quote check, rules sweep for missed sentences, capability fit, gate, spec |
| Eval | `evaluate.py` | Per-class scores; gate on answerable, not modelled and unsafe |
| API and page | `api.py`, `static/index.html` | FastAPI; per-visitor pilot state in memory, capped |

The model chooses only the metric and the grouping. Filters and periods come from the words of the question, so the
model cannot add or drop one. The metric and grouping must exist, and a metric named in the question must be the one
chosen; otherwise the rules answer and the page says so. If the question names no metric, the reading is shown as
"needs confirmation", not as an answer. For discovery the model replies with sentence numbers, so every quote is the
partner's own text. Where the partner's words are explicit (privacy, audit, "nice to", "at launch", volume), they
outrank the model's label. Each model call has a 40 second budget, after which the rules answer.

Limits. The labelled sets are small and written by the author. The offline rules were written against the first three
analyst classes and the discovery sentences, so those scores guard against regressions and say nothing about unseen
input. The four held-out paraphrases score 0 of 4 offline; they measure the model. The semantic layer export is
dbt-style, not validated by dbt. State is lost on restart.
