# deal-score-evidence-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://deal-score-evidence-desk-demo.tanglement.dev

![forecast call screen with a score per deal](docs/screenshot.png)

A sales leader goes into a forecast call with deals marked "Commit" and no easy way to check them. This desk gives each open deal one score, lowers its expected value to match, and shows the buyer quotes and missing fields behind the number. All accounts, calls and past quarters are invented.

## Try it

1. Press **Reset sample data**. Rep commit and the risk-adjusted total sit side by side, and two deals read **Commit at risk**.
2. Press **Halvorsen Freight**. You see four part scores, each MEDDPICC and "3 Whys" item with the buyer's words or "missing", the technical risks and the failed record checks.
3. Press **Add buyer line and rescore**. The line is filled in for you. Economic buyer turns **confirmed** and the score rises.
4. Press **Let the agent try to change Amount**. The write is refused, and **Audit log** shows the refusal.
5. Press **Backtest**, then **Tune on earlier quarters**. Compare the reps' Commit calls with the agents' calls on the quarter that was held out.

## Why it is built this way

- Only the buyer's words count as proof. A field the rep filled in, with no buyer quote behind it, reads "claimed by rep" and earns about a third of the credit.
- Record checks are plain rules, each tied to the stage that first requires it. A language model may only propose quotes, and code drops any quote the buyer did not say.
- Agents can write four score fields and nothing else. Stage, amount, close date and forecast category stay with people. An override needs a reason and keeps the agent's own score.
- Weights are chosen on three closed quarters and judged on a fourth. Tuning can score better on the earlier quarters and worse on the held-out one, and the screen shows both.

## Technical details

- Python 3.11 and FastAPI (`/docs`), with one static HTML page and no build step.
- `hygiene.py` holds 50 checks. `scoring.py` holds the qualification, conversation and technical risk agents and the layer that combines them. `backtest.py` fits the chance of closing with a two-input logistic curve.
- The running demo reads calls with keyword rules. Set `LLM_GATEWAY_URL` (OpenAI-compatible, with `LLM_API_KEY` and `LLM_MODEL`) to have a model propose the quotes instead. If it fails, the rules take over and the screen says so.
- The CRM is an in-memory stand-in with a write allowlist and a hash-chained audit log. One government deal is skipped and one deliberately broken record fails alone without stopping the run.
- Tests cover the stage gates, the quote check, the model fallback, refused writes, overrides, the audit chain and the held-out backtest.
- Not included: a real Salesforce connection, call recording or transcription, sign-in. The backtest shows the method, not real-world accuracy. Data is shared by visitors and resets on restart.

```sh
docker build -t deal-score-evidence-desk . && docker run -p 8080:8080 deal-score-evidence-desk
```
