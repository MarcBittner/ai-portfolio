# Bank agent deal planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bank-agent-deal-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A specialist who supports sales teams on AI deals with banks gets more requests than hours. This planner
checks each proposed AI conversation for what a bank's risk team would stop. Then it spends the hours
where help can still change the outcome, and tells every region why.

**Live demo: [bank-agent-deal-planner-demo.tanglement.dev](https://bank-agent-deal-planner-demo.tanglement.dev)**

The deals, regions and amounts are invented.

![Ten deals planned by week, with the blocked ones marked Redraw first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-agent-deal-planner/docs/screenshot.png)

## Try it

1. Look at the first screen. The regions ask for 88 hours, you have 12 a week. The plan adds $275,000 a year. Serving the biggest deal first adds $138,000. Press **Open the largest blocked deal**.
2. The AI calls customers without consent and takes card numbers. Press **Text first, the customer calls in**. One stop is gone and the plan has not moved.
3. Press **Send a link to a payment page**. The deal enters the plan, the plan now adds $463,333, and a yellow line names the deal it pushed out.
4. Press **Close** to get back to the plan, then **Credit union group, loan onboarding**, the deal that fell out. "What would get it into the plan" says 3 more hours a week would do.
5. Press **Write the reply**. The region gets the answer, the reason and the tested way in. A line under it says whether a model or the planner wrote it.

## What it does

| Part | What it does |
|---|---|
| The plan by week | Hours per deal and week, the answer, and what decides it |
| The agent's conversation | The steps the customer goes through, with each stop, its source and the ways out |
| What the region claims | Value, win chances, hours and dates, with three facts to confirm |
| What would get it into the plan | Single changes, each tested by planning again |
| Answer the region | The reply, and a sales play to run without the specialist |
| Lead times you count on | Weeks for consent, registration and approvals |
| Use your own deals | Paste a list as CSV, or press "Add a deal" |

## Why it is built this way

- **A blocked design earns no hours.** Seven checks look for things such as an AI voice calling out without consent in the US, or a payment approved by a text code alone in the UK and EU. The limit: this is a short list and a simple reading of the rules, not legal advice.
- **The plan is the best one, not a ranking.** It searches the sets of deals whose hours fit before their decision week, in half-hour steps. A test compares it with trying each combination of eight deals. The limit: it trusts the win chances you enter.
- **Big claims shrink without facts.** The lift counts by thirds: a sponsor with budget, a meeting with the risk team, a decision date in writing. The limit: thirds are a rule of thumb.
- **A model words the reply but does not decide.** Code writes the first sentence. A wording with a number that is not in the facts, or with a word such as "compliant" that the facts do not use, is thrown away. The limit: a wrong claim without a new number can pass.

![The largest deal after its redraw, now in the plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bank-agent-deal-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page] --> E[engine.ts: checks, plan, ways in]
  P --> I[io.ts: CSV, sales play, plan file]
  P --> A[FastAPI: page and reply]
  A --> R[reply.py: decision, wording check]
  R -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page and planner | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| AI | Optional OpenAI-compatible gateway, `LLM_GATEWAY_URL` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/bank-agent-deal-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn dealplan.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** deals stay in your browser's local storage. Writing a reply sends that deal's name, region, reasons and ways in to the server, and to the model if one is set. The server stores nothing.
- **Model:** set `LLM_GATEWAY_URL`, and `LLM_MODEL` and `LLM_API_KEY` if your endpoint needs them.
- **Limits:** 40 deals, 12 steps in a conversation, 26 weeks ahead. The same capacity counts for each week.
- **Rules:** US, UK and EU have their own checks. Other markets get the card rule and the house rules.
- **Not included:** a CRM connection, sign-in, call-time limits, debt collection call caps and country coverage of channels.
