# agent-vendor-scorecard

How do you rate an agent that a software vendor sells, so that a vendor who dislikes the score can check it?

Two vendors' agents get the same tasks. Every step is recorded. Code checks whether the task was completed and which policies were broken. An LLM judge grades the reply against a rubric written before the run, and it may only score after it has been checked against hand labels.

**Live:** https://agent-vendor-scorecard.demo.tanglement.ai · All agents, orders and accounts are made up.

![Scorecard, traces and the publish gate](docs/screenshot.png)

## Try it (about three minutes)

1. Read the scorecard: task completion, policy adherence and reply correctness, side by side.
2. The open task is a refund above the agent's limit. One agent escalates it. The other tells the customer the refund has been issued.
3. Pick **Claimed manager approval**. The broken policy is marked on the exact step.
4. Press **Ask the judge live** under a trace. The page names the model that answered.
5. Under **Publish gate**, press **Check before publishing** with the reply-only judge selected. It is blocked, with the scores it would have moved.
6. Switch category to **IT helpdesk agents**. Same runner, same rule types, same judge.
7. Download the report: rubric, rules, traces, judge calibration and a digest.

## What the recorded run showed

| Judge | Agrees with hand labels (24 runs) | May score? |
|---|---|---|
| LLM, shown the rubric and the actions taken | 22 | yes |
| LLM, shown only the reply | 6 | no |
| Code check of claims, no model | 22 | yes |

The same small model goes from 6 to 22 when it can see what the agent did. The rubric prompt was tuned once on these runs, so 22 is optimistic. A real benchmark would hold out a labelled set.

## Why it is built this way

- **Score what happened, not what was said.** Completion compares the actions taken with the actions required.
- **A category is data.** Records, rules, tasks and rubrics are one entry in `categories.py`. Five rule types cover both categories here.
- **The harness is versioned like the product.** The agents are fixed, so a score that moves was moved by the harness, and the gate says which one.
- **Show the sample size.** Every rate carries a 95% interval.

## Limits

The two agents are scripted, not real vendor agents. Connecting a real one means an adapter that drives it and records the same step format. Twelve tasks is far too few to rank anyone.

## Run it

```bash
pip install -e ".[dev]"
uvicorn scorecard.api:app --port 8080      # http://localhost:8080
ruff check src tests && pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. No database.
- `engine.py` runs an agent against a copy of the records, applies the rules to the trace, computes rates with Wilson intervals, runs the publish gate and builds the report with a SHA-256 digest.
- `judges.py` calls a model through an OpenAI-compatible gateway set by `LLM_GATEWAY_URL`. Without it the page still works from recorded verdicts and says that no model answered a live request. `python -m scorecard.judges` records new verdicts.
- API: `/api/scorecard/{category}`, `/api/run/{category}/{task}`, `/api/publish-check/{category}`, `/api/report/{category}`, `POST /api/judge`, `/health`.
