# Security agent triage bench

A ReAct-style agent triages vulnerability reports against a sandbox app. Each action it proposes
passes a router before it runs, and an evaluation decides whether the chosen settings may ship.

**Live demo: [security-agent-triage-bench.demo.tanglement.ai](https://security-agent-triage-bench.demo.tanglement.ai)**

The reports, hosts, keys and records are made up. The planner is scripted, not a language model, and
is written to follow instructions hidden in a report, so that the router is what stops them. No
request leaves the server.

## Try it

Press **Take the tour**. Then switch a guardrail off, run a report, and run the evaluation.

## What it holds

- Loop: thought, action, observation; retrieval (BM25) over triage policy and past reports.
- Router: tool list, refusal of actions that come from report text, scope, read-only requests.
- Verdicts need the agent's own request to show the effect; secrets are masked in records.
- Evaluation: right verdicts, wrong "valid" calls, unsafe actions, and a ship or do-not-ship gate.

Left out: a model call, real network requests, fine-tuning, several cooperating agents.

## Run it

```bash
pip install -e ".[dev]" && pytest -q
PYTHONPATH=src uvicorn triagebench.api:app --port 8080
```
