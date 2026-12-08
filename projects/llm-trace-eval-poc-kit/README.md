# llm-trace-eval-poc-kit

A proof-of-concept kit for teams that put an AI agent into production and need to know whether a change made it better or worse. You give it sample agent traces. It scores them automatically, shows where the agent fails, decides whether a new version is safe to ship, and writes the one-page success-criteria sheet a buyer signs off on.

**Live:** https://llm-trace-eval-poc-kit.demo.tanglement.ai

The sample is an invented retail support agent in three versions, 80 test cases each, over four kinds of question: order status, refunds, shipping policy and address changes. All data is synthetic.

## Try this (about 3 minutes)

1. Press **1. Run eval**. Baseline v1 and candidate v2 are scored per slice: pass rate, hallucination rate, tool-use accuracy, latency and cost. The judge's agreement with human labels is printed beside it.
2. Press **2. Open a failed case**. The customer's question, the agent's answer, each tool call, the judge's reason and the human label sit side by side. Press "Ask the LLM judge too" for a second opinion from a small model; the page says which tier answered.
3. Press **3. Cluster the regressed candidate's failures**. Failures group into error modes (invented figure, skipped lookup, wrong order id). One click saves a failure as a permanent test case; it survives a restart.
4. Press **4. Gate the regressed candidate**. v3 is cheaper and faster and breaks refunds. The gate blocks it and names the slice.
5. Press **5. Build the POC sheet**. Seven criteria with target, measured value and met / not met, plus a short narrative. Download it as Markdown.

You can also paste your own traces under "Load your own traces".

## Why it is built this way

- Code decides, the model narrates. Scores, the gate and the criteria are plain tested code. The model writes the summary sentence and a second-opinion verdict, and its text is rejected when it contains a figure that the computed table does not.
- The judge is checked before it is trusted. It is compared with human labels on every trace; the gate refuses to run on a judge below the agreement threshold. The sample includes cases where the judge is wrong (it flags a rounded refund, it misses an invented policy with no number), so the blind spots are visible instead of hidden.
- A change is judged per slice, not on one average. v3 improves nothing overall and still looks fine on three of four slices; only the slice view shows the break.
- Honest tiers. With no model reachable, everything still works from the deterministic path and the page says "offline". A small fallback model answers are labelled as such.

## Run it

```
pip install -e ".[dev]"
uvicorn poc_kit.api:app --port 8080       # http://127.0.0.1:8080
python -m poc_kit gate --candidate v3     # exit code 1: blocked
python -m poc_kit gate --candidate v2     # exit code 0
python -m poc_kit report --check          # reproduces the stored report
ruff check src tests && pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable the model features.

## Technical details

- Python 3.11, FastAPI, pure-Python metrics, SQLite for saved test cases (`DATA_DIR`, default `/tmp`), one static page. No external database, no GPU, one container.
- Traces: `trace_id`, `question`, `answer`, `spans` (kind `llm` or `tool`, name, args, result, ms), token counts, list-price cost, optional `expected_tools` and a human `hallucinated` label. Generated deterministically in `data.py`; `src/poc_kit/report.json` is the stored result and `report --check` fails if a rerun differs.
- Hallucination judge (`judge.py`): every number, date and id in the answer must appear in the question or a tool result, and a claimed refund or address change needs a successful tool call. Agreement with humans is reported as accuracy and Cohen's kappa (0.76 on the sample, threshold 0.60).
- Tool-use check: exact expected tool sequence and the customer's order id on every call.
- Gate (`evaluate.py`): blocks when a slice's pass rate drops more than 5 points, overall p95 latency grows more than 25 percent, or judge kappa is under 0.60. `python -m poc_kit gate` exits 1 on a block.
- Criteria: coverage, judge agreement, hallucination rate at most 8 percent, tool-use accuracy at least 92 percent, p95 latency at most 4500 ms, cost at most 30 percent above baseline, no slice regression.
- Latencies and token counts in the sample traces are recorded values in the synthetic data, not measurements of this service. Cost uses list prices of $1 and $5 per million tokens.
- Model calls go to the shared gateway (`LLM_GATEWAY_URL`) with a visitor header. Narrative and LLM judge are cached by the gateway when the request repeats.
- Uploads: up to 300 traces per request, evaluated in memory, never stored.
- API: `/health`, `/api/dataset`, `/api/compare`, `/api/eval`, `/api/traces`, `/api/clusters`, `/api/regression-cases`, `/api/poc-sheet(.md)`, `/api/judge-llm/{id}`, `/api/upload`.
