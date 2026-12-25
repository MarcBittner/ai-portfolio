# Payment Plan Agent for Overdue Bills

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://recovery-negotiation-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company chasing a late bill has to decide whom to contact, when, and what deal to offer,
without saying anything it should not. This app makes those choices with fixed rules, lets a
language model soften the wording, and checks the reply before showing it.

**Live demo: [recovery-negotiation-agent.demo.tanglement.ai](https://recovery-negotiation-agent.demo.tanglement.ai)**

All people and accounts are invented. The rules are illustrative and are not legal advice.

![A chat with an offer, next to the contact decision and ranked offers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/recovery-negotiation-agent/docs/main.webp)

## Try it

1. Press **Marcus**. It is 07:30 where he lives, so the contact card shows a later send time. The offer table marks his payment plan "needs approval".
2. Press **Dana**, then **1 · What are my options?**, **2 · That is too much for me** and **3 · OK, I accept**. The second offer is lower per month, and accepting records a simulated payment plan.
3. Tick **replace the model's reply with a scripted wrong one** and press **1 · What are my options?** again. The guard shows what it blocked and why, and sends the text written by code.
4. Press **Leon**, who disputes the debt, and **Tamsin**, who asked for no contact. No outreach is planned for either. **Omar** has been called seven times this week, so calls are left out.
5. Open **Review queue**, **Eval** and **Audit log**.

## Screens

| Screen | What it does |
|---|---|
| Desk | Accounts, the contact decision, ranked offers and the chat |
| Review queue | Items for a person, approved with a written note |
| Eval | Scores for the message rules and the guard, a table of decisions and a simulated experiment |
| Audit log | Recent chat turns and approvals from your own chat, chained by hash |

## How the AI is kept honest

- **Code picks the offer.** The ranked offers and their dollar figures are computed by plain functions. The model rewrites a short draft, and labels messages the rules do not recognise. The limit: a model label can count as a yes, and a draft without money can be reworded into something else.
- **Dollar figures are checked.** A plainly written amount such as $60.00 that the code did not decide gets the reply dropped for the code's text, and so does leaving out the first offer's payment. The limit: amounts written other ways, such as 60 dollars, pass.
- **Risky phrases are blocked.** A list of patterns catches lawsuit threats, credit report promises, "final notice" and similar. The limit: it is a fixed list, so "we will take you to court" passes it.

![The guard blocking a scripted wrong reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/recovery-negotiation-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> D[Contact decision]
  A --> I[Message rules, or a model label]
  I --> P[Plan the reply and pick the offer]
  P --> M[Model gateway rewrites draft]
  M --> G[Guard]
  G --> B
  A --> S[Review queue and audit log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, one static page |
| State | In memory, lost on restart |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/recovery-negotiation-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn recoveryagent.api:app --port 8080   # http://127.0.0.1:8080
```

Without `LLM_GATEWAY_URL` set, replies are the code's own text.

## Technical details

- **Contact rules:** send times at three set hours of the local day, a cap of 7 calls in 7 days, and a stated channel preference. The demo clock is fixed.
- **Offer ranking:** acceptance chance comes from a formula on the payment against free income or cash, not from real data. Offers with a chance under 8% or under $25 a month are listed as rejected.
- **A known fault:** a message with "accept" or "deal" that no earlier rule catches counts as a yes. Right after an offer, "I do not accept" records the plan.
- **Privacy:** with a gateway set, typed messages can be sent to it. The review queue and the audit chain are shared by all visitors.
- **Experiment:** the Eval screen compares a fixed email schedule, a choice from past results, and a method that learns as it goes, on simulated contacts. It shows how they work, not a gain on real accounts.
- **Not included:** real messaging, real payments, sign-in and a database.
