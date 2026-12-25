# See which audit evidence slipped this week

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://audit-evidence-drift-monitor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams often learn that a security control broke only when an auditor asks. This app checks a
sample cloud account week by week, shows what got worse and why, and answers auditor
requests from the collected evidence.

**Live demo: [audit-evidence-drift-monitor.demo.tanglement.ai](https://audit-evidence-drift-monitor.demo.tanglement.ai)**

The account, changes and results are invented. Nothing here is a certification.

![Weekly drift, with failing controls grouped under one change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audit-evidence-drift-monitor/docs/main.webp)

## Try it

1. On **Weekly drift**, pick the Nov 23 week. Under **Causes**, four findings sit under one change, a storage rollout.
2. Press **Draft owner note with model**. If the model's next step passes the checks, the note shows it under a sentence written by code. Otherwise the page says why not.
3. Pick the Dec 7 week, the latest. The list shows what regressed since Nov 30. Press the user access review row: it still passes, and the panel gives the days left unless it is refreshed.
4. Open **Auditor request** and press "Show evidence that customer data in S3 is encrypted at rest". The answer names the evidence file, the mapped frameworks and the bucket that still fails.
5. Press "Is the company FedRAMP authorized?" and then "Provide your latest penetration test report". The first claims no authorization. The second reports an evidence gap.

## Screens

| Screen | What it does |
|---|---|
| Weekly drift | Controls with status and owner, changes since the week before, and causes |
| Auditor request | A sample or typed request and the reply to it |
| Program health | Weekly trend and coverage for each framework |
| Check the checks | A self-test of each control and a count of sample requests routed correctly |

## How the AI is kept honest

- **Code decides what passes.** Each control is a field, an operator and a limit, and a missing field fails. Limit: the four weekly snapshots are generated in code, not collected from a cloud.
- **An answer draft is checked.** It is rejected if it brackets no control id, puts a control id from outside the facts in square brackets, has a digit string not found in them, or uses "all", "every", "fully" or "always". It also needs a word such as "fails" or "not" when something fails. Limit: the check looks at words, so "No bucket fails [C03]" would pass.
- **An owner note is checked too.** The model's step is rejected for more than 30 words, square brackets, digits the code did not give it, no mention of the team's first word, or the words "decrypt" or "disable". Limit: a harmful step in other words, such as "remove encryption", passes.
- **Questions with certain words skip the model.** A request containing words such as "authorized" or "certified" gets a fixed reply. Limit: it is a word list, so a question about an "ATO" is treated as an ordinary request.

![An auditor request answered from the evidence, with the model wording below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audit-evidence-drift-monitor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  L[Control library and snapshots] --> E[Check and drift code]
  A --> E
  A --> J[Background job]
  J --> M[Model gateway, optional]
  J --> V[Draft checks]
```

Findings that share a change id are grouped as one cause. A request is matched to controls by keywords and framework references, and the facts come from that week's results.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with an inline script |
| Model | optional chat-completions gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/audit-evidence-drift-monitor
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn aedm.api:app --port 8000
```

Without `LLM_GATEWAY_URL` the evidence answers still work and the page says the model was not used. The gateway must accept a request without a key or a model name.

## Technical details

- **Privacy:** there is no sign-in. With a gateway set, each model request carries the address the request reports for the visitor, and an auditor request also carries the typed text.
- **Controls:** 14 controls mapped to SOC 2, ISO 27001, FedRAMP and privacy references. The mapping is a short paraphrase made for the demo, not an official crosswalk.
- **Expiry:** a passing control with an age limit shows as expiring when 14 days or fewer remain.
- **Limits:** there is no database. Model jobs are held in memory. The API takes a typed request of 8 to 200 characters.
- **Main endpoints:** `GET /api/week/{n}`, `GET /api/trend`, `POST /api/week/{n}/ask`, `GET /api/job/{id}`, `GET /api/check` and `GET /health`.
- **Known fault:** for a cause with no linked change, such as an old access key, the owner note button shows "Not Found".
- **Not included:** no collector reads a real account, and nothing is sent to the owning team.
