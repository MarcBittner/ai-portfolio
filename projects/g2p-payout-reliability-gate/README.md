# Payout reliability gate for government payments

[![Live demo](https://img.shields.io/badge/live_demo-none-lightgrey)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

A team that sends benefits and refunds to people must not pay twice or lose a payment. This app
checks a list of payout flows for reliability gaps and asks a person to approve each fix.

**Live demo: [none at present, run it locally](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/g2p-payout-reliability-gate#run-it)**

All flows, figures and results are invented. No payment is made.

![Findings on the sample payout flows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/g2p-payout-reliability-gate/docs/main.webp)

## Try it

1. Keep the first sample and press **Analyze the sample**. The **Findings** tab lists nine findings on three of the six flows. Press **Explain** on a card.
2. On the retry card for state-benefit-batch, press **Apply (simulated)**. It is refused, because nothing is approved yet.
3. Type a name in that card's **approver name** box, press **Approve**, then **Apply (simulated)**. The card goes, and the **Audit** tab shows two entries.
4. On the idempotency card for push-to-card-payout, press **Approve**. It is refused: that flow needs a payout freeze window.
5. Open **Eval** for the score of each rule. **Bring your data** takes your own JSON list.

## Screens

| Screen | What it does |
|---|---|
| Findings | Cards with priority, proposed fix, explain, approve, apply and reject |
| Data | The flows as a table |
| Audit | Approvals, rejections and simulated applies, each with a hash |
| Eval | Each rule scored against answer keys, and fixes re-checked |
| Bring your data | A box for a pasted JSON list |

## How the AI is kept honest

- **Code decides what is a problem.** Six rules produce the findings; a model only writes the explanation when you press the button. The limit: the rules trust the input. A flow that sends the text "false" for its idempotency key is read as having one.
- **A reply is checked for new digits.** A run of digits that the prompt lacks gets the reply replaced by a template. The limit: runs are compared, not numbers. With a fact of 0.6, "6 percent" passes, and so do numbers in words.
- **Applying a fix needs an approval first.** The server refuses it otherwise, and approval refuses an empty name. The limit: the name is typed and there is no login.
- **A missing idempotency key on a busy flow blocks approval.** At 10,000 payouts a day or more, approval is refused. The limit: this covers that one rule. Other fixes on that flow can be approved, and the block assumes unique flow names, which the app does not check.
- **A fix is checked before it is applied.** The changed list goes back through the rules, and the finding must clear with no new one. The limit: the change is to the list, not to a payment system.

![A blocked finding on a high-volume flow](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/g2p-payout-reliability-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> S[session.py: approve, apply, audit]
  A --> E
  S --> E[engine.py: six rules]
  A --> V[evaluate.py: scores]
  V --> E
  A -. explain .-> L[llm.py: model or template]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Model | A chat completions endpoint, optional |
| Page | One HTML file with inline script |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/g2p-payout-reliability-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m payoutgate.evaluate
uvicorn payoutgate.api:app --port 8030
```

The evaluation rewrites `eval-report.md`. For model explanations, set `LLM_GATEWAY_URL` to the endpoint's base address. The request carries no API key and no model name.

## Technical details

- **Rules:** no idempotency key; a retry policy of "none" with failures above 0.5 percent; unbalanced ledger; reconciliation later than its target; no identity check; no dead-letter queue with failures above 1 percent.
- **Priority:** severity times 10. The idempotency rule adds daily volume divided by 10,000, rounded down.
- **Privacy:** with a model set, **Explain** sends the finding's text to it.
- **Fallback:** a refused connection or an HTTP error shows the template. Some bad addresses or replies give a server error.
- **Limits:** each analyze run gets 30 explanations. A pasted list over 500 flows, or a request declaring over 200,000 bytes, is refused.
- **Audit:** entries are hash-chained, but the app has no step that verifies the chain.
- **State:** the newest 200 used sessions are held in memory. A restart clears them.
- **Eval:** three sample lists with hand-written answer keys. Blocked findings are left out of the fix check. A score on samples written with the rules is a regression check.
- **Tests:** cover the limits of the rules, approval, apply, the eval and the model checks.
- **Not included:** payment rails, a real ledger or a database.
