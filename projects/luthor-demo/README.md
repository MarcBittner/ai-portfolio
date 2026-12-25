# A review desk for investment marketing

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A firm that sells funds must check each advert against its own policy before it goes
out, and later show who approved what. This app flags risky sentences, offers wording
approved before, sends hard cases to a lawyer and keeps a record of submissions and decisions.

There is no live demo: run it on your own machine with the commands under Run it.

The firms, funds, people and policy rules are invented.

![A flyer with its flagged sentences and the wording approved before](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/luthor-demo/docs/main.webp)

## Try it

1. Open http://127.0.0.1:8000, keep the compliance reviewer in **Acting as**, and click the Northfield flyer in the queue. Under the first claim press **Apply (re-checks)**.
2. Click the SMS in the queue and press **Apply (re-checks)**. The old wording is refused, because this message has no past-performance line.
3. Open the social post. Type a reason of 15 characters or more under the first claim and press **Send to Legal**.
4. In **Acting as** pick Marcus Hale, open **3 Legal and record** and press **Record decision** on the pitch book case. The social post's back-tested claim now shows the ruling.
5. On the same tab press **Simulate tampering**. The record now reads as broken at event 2.

## Screens

| Screen | What it does |
|---|---|
| 1 Review queue | Sample assets with owner, reviewer and open flags, and a form to submit a new one |
| 2 Claim review | Each sentence, its flags and policy section, and the choices for the reviewer |
| 3 Legal and record | Cases for the lawyer, past rulings, the audit record, exports and the rule scorecard |

## How the AI is kept honest

A model is used for one optional button, **Propose wording (AI)**.

- **A proposal only fills the box.** It is judged by the rule checks and a new-number check, and the result is shown. The limit: the number check only warns, so **Rewrite** still accepts a new number.
- **Reused wording is checked again.** Applying earlier wording runs the same rule checks as typed wording. The limit: the checks are word patterns, so "You will definitely make money." is not flagged.
- **Half of the eight rules cannot be waived.** A flag under one of them cannot be waived. The limit: the role is taken from the request, so this is not a sign-in.
- **Sign-off waits for each flag.** Each flagged claim needs a decision, and the revised text is checked once more. The limit: a waived flag is excused.

![The record after a simulated edit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/luthor-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> D[Review desk]
  D --> R[Rule checks]
  D --> H[Hash-chained record]
  A --> E[Rule scorecard]
  A -.->|optional| G[Model gateway]
```

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| Record | Hash chain with `hashlib.sha256`, CSV and PDF export |
| Storage | Process memory |

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn luthordesk.api:app    # http://127.0.0.1:8000
```

For **Propose wording (AI)**, set `LLM_GATEWAY_URL` to a chat gateway that takes requests with no model name or key.

## Technical details

- **Rules:** eight checks, scored on 22 labelled sentences by the **Run scorecard** button.
- **Earlier wording:** a past decision is offered when the rule and the count of numbers match and enough words are shared. One tied to a fund is offered for that fund alone.
- **Rulings:** a lawyer's decision applies to sentences that break the same rule and contain one of its scope words, including ones already waiting.
- **Exports:** an exported CSV of up to 400,000 characters can be checked on the page. A file with its last rows cut off, and no other change, is reported while the server holds the record.
- **Privacy:** there is no sign-in. Visitors of one server share the data, and each can reset it. With a gateway set, the flagged sentence, its rule and the visitor's address are sent to it.
- **Storage:** a restart clears everything. The oldest submitted assets are dropped beyond 60 in total.
- **Not included:** real regulation text, user accounts or a database.
