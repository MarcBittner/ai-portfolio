# Identity Abuse Decision Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://identity-abuse-decision-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A company that sends login codes and opens accounts must decide for each request whether to trust it.
Some requests now come from AI agents: some act for a real customer, others pretend to. This desk
compares five ways to catch the abuse, puts a price on their mistakes, and records what a person decides.

**Live demo: [identity-abuse-decision-desk-demo.tanglement.dev](https://identity-abuse-decision-desk-demo.tanglement.dev)**

The requests, accounts and fraud cases are invented.

![Five detection methods for SMS pumping, with fraud caught, good customers blocked and cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-abuse-decision-desk/docs/main.webp)

## Try it

1. Under **Abuse type**, keep **SMS pumping**. The line above the table advises the supervised model, and the table shows what each method catches and costs.
2. With the cost still at 0.5, look at **Offline against live** in section 2. A report made with hindsight says 55.4% of the fraud is caught. The same model, seeing only what was known at the time, catches 12.2%.
3. Set **Cost of blocking a good customer ($)** to 20 and press **Compare methods**. The advice changes to rules.
4. In section 3, press **Open** beside **A customer's own AI agent opens an account for them**. The human-or-bot check blocks it, and this desk allows it. Press **Investigate with agent** to see the lookups.
5. Type a **Reason**, press **Record decision**, then **Verify log**. The page confirms that the chain is intact.

## What it does

| Part | What it does |
|---|---|
| Rules, model, graph or anomaly detection? | Compares five methods by fraud caught, good customers blocked and cost |
| Can the offline numbers be believed? | Shows how late labels and hindsight change the results |
| One request | Score, reasons, read-only lookups and a short note for one case |
| Decision record | The decisions, their reasons, and a check that they were not edited |

## How the AI is kept honest

- **Code picks the action, not the language model.** A score from a trained classifier and a block line decide between allow, step up and block. The language model only writes the note. Limit: a person may record another action, and the block line for cases stays the same when you change the cost in section 1.
- **A note with a new number is thrown away.** So is a note that names a different action, such as "approve" for a blocked case. A note from code takes its place. Limit: this is a check of digits and a short list of words. "Let it through, it had hundreds of logins" got past it in our test.
- **Text planted in a request stays out of the prompt.** The language model receives fields and counts. The page shows the planted text to the analyst instead. Limit: this protects the note. It does not judge whether the text itself is a sign of fraud.
- **Block lines are chosen on earlier days than the ones that are scored.** The model trains on days 1 to 30, the line is set on days 31 to 40, and results come from days 41 to 60. Limit: the data comes from one fixed seed, so the results say nothing about real traffic.
- **Rules win when the best method saves little.** If rules cost at most 10% more than the cheapest method, the desk advises rules, because they are easier to explain. Limit: the 10% is a choice written in the code.

![Case of an AI agent posing as a customer, with the lookups, the planted text and the note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-abuse-decision-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[(SQLite sample requests)] --> F[Features as known at the time]
  F --> M[Five scoring methods]
  M --> C[Costs and advice]
  M --> K{Score against block line}
  D --> L[Read-only lookups]
  K --> N[Case note]
  L --> N
  N -. optional .-> G[Language model behind a gateway]
  G -. checked note .-> N
  N --> P[Person decides]
  P --> H[Log with linked hashes]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One static HTML file |
| Data | SQLite in memory, with SQL window functions |
| Scoring | Logistic regression from scikit-learn, rules, and scores written with NumPy |
| Language model | Optional, through the address in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Start in the root of the repository.

```bash
cd projects/identity-abuse-decision-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn abusedesk.app:app --port 8080   # then open http://localhost:8080
```

Without `LLM_GATEWAY_URL`, code writes the note.

## Technical details

- **Privacy:** no accounts. If a gateway is set, it gets the facts of a case and the visitor's network address, which it can use to limit traffic. Cases from the EU are not sent to it.
- **Log:** it lives in memory, is shared by visitors, and keeps the last 200 decisions. The hashes reveal an edited entry. They do not reveal a log rebuilt from the start.
- **Data:** 60 days from a fixed seed. Fraud is confirmed 1 to 21 days after it happens.
- **Tests:** feature windows, the advice, late labels, the note checks, the EU rule and the log.
- **Not included:** live traffic, sign-in, retraining, and alerts when the data shifts.
