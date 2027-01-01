# Sales call to CRM: what may write itself?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sales-call-crm-rollout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A tool that reads sales calls and fills CRM fields did well in the beta. At full size it can write wrong values that nobody notices, or cost more than the budget. This page decides, field by field, whether a plain rule is enough, which model is worth its bill, and where the rep must confirm.

**Live demo: [sales-call-crm-rollout-demo.tanglement.dev](https://sales-call-crm-rollout-demo.tanglement.dev)**

The calls, people, companies and products are invented. The two models' answers are real, recorded once.

![The plan for a full rollout, its cost and the budget advice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sales-call-crm-rollout/docs/screenshot.png)

## Try it

1. Press **Beta: 150 reps**, then **Full rollout: 2,500 reps**. Under "Since your last change" you read that **Next meeting** loses its large model, because the bill would pass the budget.
2. Press **Raise the budget** to $3,507. The large model comes back, and the total cost falls.
3. In the row **Fleet size**, press the box under **Rules**. You see the call where a rule wrote 45 trucks. The buyer had sold seven of them.
4. There, set **Wrong values you accept in 100 calls** to 10. The field changes from "Rep confirms" to "Writes itself".
5. Press **A call full of corrections**, then **Run this call**. You see what would be written, what the rep confirms, and who answered.

## What it does

| Part | What it does |
|---|---|
| Ship it like this | The best plan inside the budget, its bill and the rep hours |
| Who reads which field | Right, wrong and missing answers for each way to fill a field, with the calls behind them |
| Try the plan on a call | Runs your own call through the plan |
| Put a vendor or another model next to ours | Scores a pasted CSV on the same calls |
| Reset sample data | Restores the starting values |

## How the AI is kept honest

- **A field writes itself only when the test proves it.** The page takes the errors seen and works out the highest true error rate that still fits them, at 95% confidence. Zero errors in 40 calls can still mean 7.2 in 100. The limit: the bill prices only the errors seen, and the plan is picked and proven on the same calls. The page also shows what the errors it may have missed would cost.
- **A model must quote the call.** Code looks for the quote in one line of the call and checks the value's form. If either fails, the rep is asked. The limit: a true quote can still sit beside a wrong value.
- **A call is paid for once per model.** The plan prices fields together, since a second question costs little. The limit: no caching discount is counted.
- **The page says who answered.** Without `LLM_GATEWAY_URL`, or when the model fails, rules answer. A stand-in for a model waits for the rep. The limit: rules miss much, so the rep types more.

![Each way to fill a field, and the call behind a wrong fleet size](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sales-call-crm-rollout/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI: main.py]
  A --> P[plan.py: best mix]
  A --> T[trial.py: one call]
  P --> L[(40 labelled calls and recorded answers)]
  T --> R[rules.py]
  T --> C[check.py]
  T -. optional .-> G[gateway.py: model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Search | NumPy |
| Model | Optional, OpenAI-compatible, through httpx |
| Tests | pytest, Vitest, ruff |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/sales-call-crm-rollout
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest -q
python -m uvicorn callrollout.main:app --port 8080
```

For a live model set `LLM_GATEWAY_URL` (without `/v1`), and if needed `LLM_API_KEY`, `LLM_MODEL_SMALL` and `LLM_MODEL_LARGE`. To test another model, run `python -m callrollout.record --model NAME` and paste the output.

## Technical details

- **Privacy:** the server stores no call and no setting. With a gateway set, a call you run goes to that model.
- **Limits:** the sample calls are short extracts, while the bill assumes 6,000 tokens a call. Prices and rep seconds are starting values, not quotes. Model calls stop at 60 an hour.
- **Data:** `calls.yaml` holds the calls and labels, `recorded.csv` the answers of two hosted models, taken on 1 January 2027. Each read all calls in one sitting.
- **Tests:** the plan is checked against cases worked out by hand and against a plain loop over each mix.
- **Assumptions:** the reps you enter all use the tool. A rep who confirms catches the error. A wrong value written unseen costs 300 seconds to repair.
- **Left out:** writing to a CRM, sign-on and rate planning. These need a real system.
- **Main choice:** a fixed chain from rule to small to large model. The fields are known, and a chain has a bill you can work out.
- **At ten times the size:** queue the calls and batch the CRM writes.
- **People's data:** recorded calls hold personal data. Consent, a retention period and a contract with the model provider come first.
