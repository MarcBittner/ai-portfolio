# multi-site-ops-metrics-chat

Ask an operations question about a group of 65 practices in 8 states and get a table back. A model chooses which metric you meant; code checks that choice against a fixed list, builds the query and runs it. Questions that ask for individual patients are refused before any model sees them.

**Live:** https://multi-site-ops-metrics-chat.demo.tanglement.ai (all practices and numbers are invented; the database holds no patient rows).

## Try this (about 3 minutes)

1. Click **Denials by state**. Read the table, then the query and the metric definition under "How it was answered".
2. Click **Worst offices, one state**. The question names a state, a month and a count; all three show up in the plan.
3. Click **Asks for patients (refused)**. The answer is a refusal and the page says no model call was made.
4. Click **Own words (model helps)**. The rules cannot read this phrasing, so the model proposes a plan; code accepts it only if it is valid. If the free model is busy the page says so and the question goes unanswered.
5. Click **Out of scope (abstains)**. It says no metric matches and lists the ones that exist.
6. Press **Show evaluation**: 27 labelled questions, scored per class, with a pass/fail gate.

The page labels which tier answered. When the free small model is busy or off, the plan comes from the offline rules and the page says so.

## Why it is built this way

- An office manager should be able to ask in their own words, but a chat box that writes its own SQL can leak or break things. Here the model fills in six fields (metric, grouping, state, month, order, limit) and nothing else.
- Every field is checked against the metric list. An unknown metric, an extra key or an out-of-range limit is rejected and the rules answer instead.
- Ratios are computed as total over total (denials / claims across the group), never as an average of per-practice percentages.
- Anything that asks for a person, or tries to write, is stopped by plain code before the model call, so patient details cannot reach a model by accident.

## Run locally

```bash
cd projects/multi-site-ops-metrics-chat
pip install -e ".[dev]"
PYTHONPATH=src uvicorn opsmetrics.api:app --port 8080
pytest -q
python -m opsmetrics.evaluate   # exits 1 if any class drops below the gate
```

Set `LLM_GATEWAY_URL` to use a model; without it the rules answer and the page says so.

## Technical details

- Python 3.11, FastAPI, SQLite in memory (rebuilt on start from a fixed seed), one static page.
- `semantic.py` is the metric list; `plan.py` validates a plan and compiles parameterised SQL (values are bound, never pasted in); `guard.py` refuses personal and write requests; `rules.py` is the offline mapper; `llm.py` calls the shared gateway with a 60-token cap and parses JSON from the reply; `ask.py` ties them together.
- The model's plan is used only if `plan.validate` accepts it; the page shows whether it agrees with the rules' plan.
- `evaluate.py`: 15 answerable, 7 refuse, 5 abstain; the gate is 100% per class on the offline path.
- Container: non-root, listens on `$PORT`, `GET /health`, 192 MB (`oracle.conf`).
- Limits: the data is synthetic and the semantic layer has 10 metrics; no real practice-management system is connected.
