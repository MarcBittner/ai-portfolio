# Department Automation Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://department-automation-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams across a company all want some chore automated, and one person has to choose what
to build first and show that it works. This app gives each request a decision and ranks them,
then tries the built tools on a week's inbox while a person checks.

**Live demo: [department-automation-desk.demo.tanglement.ai](https://department-automation-desk.demo.tanglement.ai)**

The company, the requests and the inbox are all invented.

![The ranked requests with an invoice pilot underneath](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/department-automation-desk/docs/main.webp)

## Try it

The demo state is shared by visitors.

1. Press **Reset sample data**. Six requests are listed with hours a month, build days, months to pay back and a decision. Invoice matching is first. Rejecting applicants is marked "People decide".
2. With **Match supplier invoices to purchase orders** selected, press **Run on this week's inbox**. Three invoices are ready to pay, one is held because the amount differs and one has no order number.
3. Press **Approve** on all five rows, then **Roll out to the team**. The hours saved figure at the top goes up.
4. Under **New request from a team**, press **Use the example**, then **Assess request**. It joins the list as "Queue", with a short build brief.
5. Select **Answer repeat policy questions** and press **Run on this week's inbox**. Three answers name a handbook section. The gym question goes to the People team.

## What it does

One screen.

| Part | What it does |
|---|---|
| Opportunities, best first | The ranked list, with the hours saved by rolled-out tools |
| Build brief | A short note on what a tool would read, propose and leave to a person |
| Run on this week's inbox | A trial run of one tool, with **Approve** and **Wrong** on each result |
| Roll out to the team | Adds the tool's hours to the saved total after the trial |
| New request from a team | A form that scores a new request and writes its brief |

Four requests have a working tool: invoice matching, policy answers, ticket routing and interview booking.

## How the AI is kept honest

- **The order of the list is arithmetic.** The model writes text and has no say in the order. The result is only as good as those numbers, and a new request is assumed to read free text and to have 60% of its work done by the tool.
- **A ticked box keeps a decision with people.** A request marked "Decides about a person" gets "People decide", however fast it would pay back. The limit: the app relies on the tick. A request about rejecting applicants with the box left empty is scored like any other.
- **Rollout waits for a full check.** The server refuses it until every item of the latest run is reviewed and at least 80% are approved. A new run that finishes takes the rollout back. It does not know who did the reviewing.

![The policy pilot, with answers tied to handbook sections and one question sent to a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/department-automation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] --> A[FastAPI app]
  A --> C[Scoring and four tools]
  C -->|free text| L[Model endpoint]
  A --> M[(State in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | One HTML file with its own script, no build step |
| AI | An HTTP chat endpoint set in `LLM_GATEWAY_URL`; the code names no model |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model endpoint is optional: without one, the brief comes from a template, policy answers quote the handbook and unclear tickets are held.

```bash
cd projects/department-automation-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
export LLM_GATEWAY_URL=      # optional: address of a /v1/chat/completions service
uvicorn opsdesk.api:app --port 8080
```

Then open port 8080.

## Technical details

- **Model use:** briefs, policy answers and tickets that match no keyword. The rest is rules.
- **What leaves the app:** with an endpoint set, the request's team, title and pain text are sent to it, or the ticket, or the question with its handbook passage. So is the caller's address as the server sees it, in an `x-visitor-id` header. The request carries no key and no model name.
- **Limits:** visitors can add 20 requests until someone presses **Reset sample data**. State is lost on restart.
- **Known gap:** a model reply with the wrong shape, such as a list where a team name belongs, can make a run or a new request fail.
- **Not included:** sign-in, saved history and links to real company systems.
