# Scoping a payment integration from a merchant's email and logs

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A merchant asks to accept health savings card payments, and the team has to say what the work
is before promising a date. This app reads the email, replays the merchant's payment events
and drafts a plan with working days, problems found and questions to ask.

There is no live demo. It runs on your machine with the steps under Run it.

All merchants, orders and logs are invented.

![A merchant profile, replay findings and an integration plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/merchant-integration-scoping-desk/docs/main.webp)

## Try it

1. Press **1. Supplement store, standard checkout**, then **Scope this merchant**. The platform, gateway and charge timing each show the words they were read from. The replay is clean and the plan is 3.5 working days.
2. Press **2. Subscription brand, split payment** and scope it. The findings list blocking problems first, each with its order, and the plan gains fix steps.
3. Press **3. Headless storefront, charge on shipment** and scope it without a model. The platform and the charge timing stay unknown, the replay reports a capture 216 hours after authorization, and the plan asks both questions.
4. Press **Write the call brief** for a short summary to use on the call.
5. Press **Show evaluation** to see how the rules and the replay do on labelled examples.

## What it does

| Part | What it does |
|---|---|
| Profile | Platform, gateway, charge timing, subscriptions and split payment from the email |
| Webhook replay | Checks the payment events in the order they arrived |
| Integration plan | Steps with planning days, and questions for unknown fields |
| Call brief | A few sentences from the computed facts |
| Evaluation | Rules on labelled emails and logs, without a model |

## How the AI is kept honest

- **Rules read the email first.** With the model box ticked, a model is asked when the rules leave the platform or the charge timing unknown. It fills only those two.
- **Findings and days come from code.** The replay compares event ids, event times and amounts in cents. A field filled by the model can change which steps are planned.
- **The brief is checked for new numbers.** If it holds a group of digits that is not in the facts, or runs over 600 characters, a template is shown. Numbers written as words and wrong wording get through.

![A headless storefront with unknown fields and questions to ask](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/merchant-integration-scoping-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Email] --> R[Rules]
  R -.->|unknown fields| M[Model gateway]
  M -.->|value and quote| R
  W[Payment events] --> P[Replay]
  R --> P
  R --> S[Plan]
  P --> S
  S --> B[Call brief]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Page | One static HTML file with its script inside |
| Data | Invented samples in code, no database |
| AI | An optional gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/merchant-integration-scoping-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn mis.api:app --app-dir src --port 8080
```

Open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to turn on the model.

## Technical details

- **Authorization windows:** some differ by gateway. They are illustrative, not any provider's terms. An unknown gateway gets 7 days.
- **Readiness:** the plan shows calendar days once the platform is known, even if other fields are not. It is marked not ready to quote while a field is unknown.
- **Days:** planning defaults written in the code, not measurements.
- **Input:** an email of 10 to 1,500 characters and at most 200 events. A non-numeric event time can end in a server error.
- **Model:** when set and asked, it receives the email to read fields, or the computed facts to write the brief. The gateway also gets the network address the request reports.
- **Not included:** a sign in, saved results or a connection to any payment provider.
