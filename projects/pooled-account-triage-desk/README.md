# Which business accounts need a person this week

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pooled-account-triage-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small team looks after hundreds of business customers and cannot talk to them all. This
app reads each account's usage, seats, tickets and renewal date, picks who needs a person
and fits those into the hours the team has.

**Live demo: [pooled-account-triage-desk.demo.tanglement.ai](https://pooled-account-triage-desk.demo.tanglement.ai)**

The accounts, figures and customer comments are invented.

![This week's accounts and the hours they need](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pooled-account-triage-desk/docs/main.webp)

## Try it

1. With **Human hours this week** at 20, press **Reset sample data**. **This week** lists the accounts a person takes in 20 hours, and below them the ones that do not fit.
2. Click the first account in the list. You see its signals, why a person takes it, and a draft note.
3. Press **Approve draft**. It reads "Marked approved" and nothing is sent.
4. Drag **Human hours this week** to 40. "A person takes" goes from 9 to 18 and "Waiting for hours" drops from 38 to 29.
5. Open **Voice of customer** and press **Queue this play** on the first theme. The button shows how many accounts were queued.

## Screens

| Screen | What it does |
|---|---|
| This week | Accounts that fit the hours, and those that wait |
| Whole book | The 240 accounts, with search and a route filter |
| Voice of customer | Customer comments grouped into themes, each with steps |
| Account panel | Signals and reason, plus a draft and action buttons where they apply |

## How the AI is kept honest

- **Routing is rules with a written reason.** A model takes no part in it. The limit: the thresholds are picked by hand.
- **The hours are the budget.** Accounts are ordered by value at stake and urgency per hour, and the ones that do not fit stay listed. The limit: it is a simple greedy fill, not a best possible plan.
- **A model draft is checked.** It is replaced by the template if it lacks the account name, uses a listed word such as "free" or "promise", or has digits not found in the allowed text. The limit: other offers, "discounts" among them, and numbers written as words pass.
- **Team wording stays apart.** The template uses only the customer wording of a signal, and a departed sponsor has none. The limit: a model draft is not checked for that.

![The account panel with its signals and draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pooled-account-triage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[240 invented accounts] --> T[Signals and routing rules] --> W[Weekly plan]
  B[Browser page] --> A[FastAPI app] --> T
  A -->|draft, optional| M[Chat completions endpoint]
  M --> C[Draft check or template] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | Static HTML, CSS and script files with no build step |
| Data | No database. State is kept in memory |
| AI | Optional. A chat completions endpoint set in `LLM_GATEWAY_URL`, with `LLM_API_KEY` and `LLM_MODEL` |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
python -m triagedesk
```

Then open port 8080 on your machine.

## Technical details

- **Model use:** when an endpoint is set, opening an account that needs an action asks it for a draft. If the endpoint returns an error status or refuses the connection, the template is used and the screen says why. Some broken replies end in a server error.
- **Privacy:** there is no sign-in. State is shared by visitors and resets on restart.
- **Play queue:** queuing a theme leaves out accounts routed to a person.
- **Limits:** no mail is sent, no customer system is connected, and themes are matched by keyword. Whether a play worked is not measured.
- **Tests:** they cover routing, the hours budget, the draft check, a model that fails and the web routes.
