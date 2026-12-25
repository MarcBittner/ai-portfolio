# Digital banking error budget desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://digital-banking-error-budget-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a bank's app starts failing, the person on call has to find the cause fast without making
things worse. This app raises the alarm, shows the evidence, blocks some risky actions, such as a
replay that could move money twice, and writes up the incident.

**Live demo: [digital-banking-error-budget-desk.demo.tanglement.ai](https://digital-banking-error-budget-desk.demo.tanglement.ai)**

The bank services, members, measurements and incidents are invented. Actions are simulated.

![The incident board with the investigation result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/digital-banking-error-budget-desk/docs/main.webp)

## Try it

1. The page opens on **Transfer errors after a release**. The funds-transfer row shows an alert of "page" and the other services are quiet.
2. Press **Run the investigation**. A rules verdict appears and the cited evidence lights up.
3. Press **Route member transfers to transfer-rail-b**. It is blocked, with the reason. Press **Roll the EKS deployment back to the previous image**. It is allowed, and the 5 minute burn rate drops.
4. Press **Write the postmortem** to see the summary, timeline, follow-ups, audit log check and control table.
5. Pick **Mobile deposit failures on a payday morning**, investigate, and press **Replay the failed requests**. It is blocked because some requests carry no idempotency key, so a replay could move money twice.

## What it does

| Part | What it does |
|---|---|
| Pick an incident | Five prepared incidents |
| SLOs and error budget | Objective, burn rate, budget left and alert for each of four services |
| Investigate | A verdict from rules, a model's second reading and the evidence |
| Act | Five possible actions, each allowed or blocked with a reason. The approver name is filled in and takes 2 to 40 characters |
| Postmortem and control evidence | A written review, the audit log check and a table of controls |
| Check the checker | Runs the rules and action gate on 40 variants |

## How the AI is kept honest

- **Rules decide what is allowed.** The action gate uses the cause found by code, not the model's. Limit: the approver name is not checked against a login, and two spaces count as a name.
- **A model verdict is checked for form.** A text cause outside the list gets it rejected. Limit: the reasoning is not checked, and a reply of the wrong shape can fail the request.
- **A model summary is checked for numbers.** Its ordinary digits are compared with the incident facts, and a draft that fails is replaced by one from code. Limit: commas are dropped and parts of clock times count, so some wrong numbers pass, as do numbers in words.
- **The audit log is hash chained.** The postmortem recomputes the hashes and says whether they verify. Limit: the log is held in memory, and dropping the last entries or recomputing hashes would not be caught.

![The postmortem with its audit log and controls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/digital-banking-error-budget-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[Seeded measurements] --> A
  A --> R[Rules verdict and action gate]
  A --> L[Audit log and postmortem]
  A -.evidence and facts.-> G[Model gateway]
  G -.verdict and summary.-> C[Checks]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI with Pydantic, run by Uvicorn |
| Page | One HTML file with its script inline |
| Operations files | alert rules, Terraform, an Argo Rollouts canary |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/digital-banking-error-budget-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m bankdesk.evaluate
.venv/bin/uvicorn bankdesk.api:app --port 8080
```

Then open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` to a gateway that takes chat requests with no key and no model name. Without it, the rules run alone and the page says so.

## Technical details

- **Alerts:** an alert fires when both of its windows burn too fast: 14.4 times over 1 hour and 5 minutes, 6 times over 6 hours and 30 minutes, and 1 time over 3 days and 6 hours. The last raises a ticket, not a page.
- **Operations files:** `deploy/rules.yaml` is generated from the objectives, and a test keeps them in step. The files under `deploy` were not applied to a cloud account or cluster here.
- **Privacy:** no database. A model call sends invented evidence or facts and a random incident id as the visitor id. A typed approver name is kept in memory, in the audit log and the written review.
- **Sessions:** kept in memory, and the oldest are dropped past 200.
- **Evaluation:** the variants were written alongside the rules. It checks expected causes and that listed unsafe actions are blocked, not that safe ones are allowed. It says nothing about real incidents.
- **Controls:** the mapping to control names is an illustration, not an audit opinion.
