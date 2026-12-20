# Model lifecycle agent desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live demo: https://model-lifecycle-agent-desk-demo.tanglement.ai

A shared AI platform ships many model and prompt changes for a wellness shop's product features. Before one goes to production someone has to check the eval, the live monitoring, the monthly cost against the team's budget and that the reviewers in each region have signed. This desk gives that job to a tool-calling agent, and then checks the agent.

## What you see

1. Open the page. A release is preloaded: an embedding model that improves retrieval but would cost 1.5 times its budget.
2. The agent calls four tools (eval, monitoring, cost, sign-offs) and proposes **promote**, because its headline eval is good.
3. The gate re-derives the verdict from the numbers and overrules it: **hold**, with the dollar figure.
4. Try the Review summarizer canary: overall quality passes, Chinese and Portuguese reviews fell behind production, so the verdict is **rollback**.
5. Try the Recommendation reranker: all numbers are clean, but the China reviewer has not signed and that region is next on shift in 13 hours.

The eval table on the page scores the gate and the agent alone on 8 labelled releases. The agent alone gets 3 of 8. The gate gets 8 of 8.

## Quick start

    pip install -e .[dev]
    pytest -q
    PYTHONPATH=src python -m lifecycle_desk.evaluate
    PYTHONPATH=src uvicorn lifecycle_desk.api:app --port 8080

## Technical details

- Python 3.11, FastAPI, no database, no network calls. Data is synthetic.
- Tools are plain functions with a name and a doc string (`TOOLS` in `engine.py`), the shape a LangChain `StructuredTool` or LlamaIndex `FunctionTool` wraps; the planner here is a fixed optimistic policy so the demo is reproducible and free. A model-driven planner would replace `agent()` and nothing else.
- `decide()` is the only source of a verdict: eval floor, per-locale drop against production, p95 latency limit, projected monthly spend against budget, and a sign-off from every region a change touches. A quality failure on a canary is a rollback; any other failure is a hold.
- Follow-the-sun handoff: each region has a shift window in UTC. A missing sign-off reports the reviewer and the hours until their region is on shift.
- `python -m lifecycle_desk.evaluate` prints per-class numbers and exits 1 if the gate misses a label.
