# Client security delivery desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-security-delivery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

One security team looks after several colleges. Each has its own contract and its own open
problems. This desk shows the security lead what to raise this week, what is still unfixed,
and whether a new request can be promised.

**Live demo: [client-security-delivery-desk-demo.tanglement.dev](https://client-security-delivery-desk-demo.tanglement.dev)**

The colleges, staff and findings are invented.

![Items to escalate this week, the client colleges and their findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-security-delivery-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Escalate this week** includes an overdue incident update, and finding RB-101, which is past due with no owner.
2. In the RB-101 row, pick a name under **Choose owner** and press **Assign**. The status becomes **Assigned**.
3. In the RB-102 row, pick Lena Park under **Checked by** and press **Close as validated**. It is refused, because there is no evidence. Type what the retest showed in **Retest evidence**, at least 15 characters, and press it again. The status becomes **Closed**.
4. Under **New request from a client**, keep Riverbend College, Penetration testing oversight and 40 hours. Press **Check against contract and capacity**. You see a scope gap and a funding gap.
5. Press **Draft status report**. A report for the college appears, with a line saying who wrote the summary and the check result.

## What it does

| Part | What it does |
|---|---|
| Escalate this week | Past-due findings, critical or high findings with no owner, and overdue incident updates. Closed and excepted findings are left out |
| Client institutions | A card for each college with open items and contracted hours |
| Findings | Assign an owner, report a fix, close after a retest, or record an exception |
| New request from a client | Checks a service and a number of hours before anyone promises it |
| Team capacity this month | Booked hours and total hours for each person |
| Client status report | A dated text report for the selected college |

## How the AI is kept honest

- **A finding closes only with at least 15 characters of retest evidence, from a name other than the fixer's.** The server checks both. The limit: there is no sign-in and names are compared as typed, apart from outer spaces, so anyone can pick another name.
- **A new request is checked for contract scope, contracted hours and staff time.** Each gap is listed on its own. **Commit to plan** appears after a check with no gap, and the server checks again on commit. The limit: booked hours are worked out from planned hours and committed requests, not from timesheets.
- **An exception needs an approver, a reason and an end date within 365 days.** The limit: the approver is free text, and nothing reopens the finding when the date passes.
- **Code writes the counts in the report.** A model may add a short explanation. Code can drop it, for example when it leaves out the ID of a critical or high finding that is neither closed nor excepted. The limit: the checks on numbers and wording are rough, so wrong figures and wrong descriptions get through.

![A new request refused with a scope gap and a funding gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-security-delivery-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[rules.py]
  A --> RP[report.py]
  RP -->|optional| G[Model gateway]
  A --> D[Sample data in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web | FastAPI, Pydantic and Uvicorn, with one static HTML page |
| Model | Optional gateway set by `LLM_GATEWAY_URL`; the code names no model |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. From the repository root:

```bash
cd projects/client-security-delivery-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn secdesk.api:app --port 8080   # then open http://localhost:8080
```

For a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` with no key or model name. Without it the summary is standard wording with the counts.

## Technical details

- **Capacity:** for the sample hours, each college's security officer carries about half of its planned hours, and the two analysts share the rest. A request goes to whoever has the most hours free, and is added whole to that person.
- **Incidents:** logging an update moves the next one to two days ahead.
- **Data:** due dates are set relative to the day the sample is loaded. It is held in memory, shared by all visitors and lost on restart. The plan takes up to 50 committed requests.
- **Privacy:** there is no sign-in and no database. With a model, the college name, its open findings with owners, its latest incident updates and the network address the request came from go to the gateway. Updates are free text, so do not type anything private.
- **API:** FastAPI lists the endpoints at `/docs`.
- **Tests:** pytest covers escalation, closing, exceptions, request gaps, the report check and the API.
- **Not included:** ticketing or scanner connections.
