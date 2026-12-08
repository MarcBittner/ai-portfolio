# agent-trace-eval-demo

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

![Failure patterns turned into eval cases, then a gate result](docs/screenshot.png)

A working demo of the loop an AI team runs on a production agent: look at its traces, find the failures that repeat, turn each pattern into a permanent test, fix the agent, and block any later change that makes one part of it worse.

The agent is an invented customer-support agent that looks up orders, issues refunds, changes account details and hands angry customers to a human. It has 72 recorded requests, 19 of which went wrong. The same page also carries a short talk track, so it works as a script for explaining the idea to an engineering team.

**Live:** https://agent-trace-eval-demo.demo.tanglement.ai

All data is synthetic.

## Try this (about 3 minutes)

1. Open a failing trace. The span waterfall shows each model and tool call, and the scorer that caught the problem names the reason.
2. In **Failure patterns**, the 19 failures sit in 4 groups. Press **Turn into eval case** on each. The cases are stored and join the eval set.
3. In **Eval**, run **v1-prod**, the shipped agent. Its score drops from 100% to 63% because the eval now contains its own mistakes. Run **v2-fixed**: 100%, gate passed.
4. Run **v3-lite**. It is cheaper and faster, and the overall score looks fine at 84%, but the gate blocks it: `account_change` fell from 100% to 0%, because it skipped the identity check. Open a failed case to see why.
5. In **Judge audit**, pick `length-judge` and press Run eval. It is refused: it agrees with the human labels on 54% of traces, and the bar is 85%.
6. **Explain with a model** on any pattern asks the shared LLM gateway for a one-line cause. The page shows which model tier answered. A small fallback model is labelled as one.

## Why it is built this way

- **Code decides, a model explains.** Pass and fail come from four deterministic scorers (policy order, grounding, escalation, efficiency). A model never changes a score.
- **Patterns, not single failures.** Failures are grouped by what went wrong, so one click covers every trace with the same cause.
- **Slices, not averages.** The gate compares each slice with the baseline and names the one that fell, even when the overall score rose.
- **The judge is audited first.** A judge scores only after matching 24 human-labelled traces at 85% agreement and kappa 0.70. The rule judge sits at 92% (two labels differ on purpose, so the audit is not trivially perfect).
- **Reproducible.** Every run is stored with a dataset hash. **Re-run & compare** recomputes it and checks the stored result.

## Run it

```bash
pip install -e ".[dev]"
uvicorn trace_eval.api:app --port 8080     # http://localhost:8080
trace-eval --candidate v3-lite             # exits 1 and names the blocked slice
pytest -q
```

## Technical details

- Python 3.11, FastAPI, pydantic, SQLite (in memory, rebuilt on start), one static page with no build step.
- `data.py` builds 72 requests across four slices; traits such as a leading-zero order id or a legal threat decide which agent bug a request triggers. `agents.py` simulates three agent versions deterministically and emits traces as spans (kind, name, args, result, ms, error) with token cost per model size.
- `scorers.py`: `policy` (a refund needs a prior lookup, an account update a prior identity check), `grounded` (every fact the answer states must appear in a successful tool result), `escalation`, `efficiency` (at most 4 tool calls and 6 s).
- `patterns.py` assigns each failing trace to a cause from its failed scorers and span errors, with count, slices, cost share and an example reason.
- `judges.py` computes agreement, Cohen's kappa and the confusion matrix against the human labels; `registry.py` refuses an uncalibrated judge before any run is written.
- `evaluate.py` runs a candidate over the eval set and gates it against `v1-prod`: any slice down more than 5 points, or the overall rate down more than 5 points, blocks.
- `llm.py` calls `LLM_GATEWAY_URL/v1/chat/completions` with a short prompt and returns `x_tier` and `x_label` for display. Without a gateway the page says no model answered.
- The two code snippets on the page are illustrative; the demo does not ingest outside traces.
- Container: non-root, `$PORT`, `GET /health`, read-only root, 256 MB.
