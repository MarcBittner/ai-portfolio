# Payments reliability, infrastructure code and post-mortem desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payments-slo-iac-postmortem-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that runs card payments has to know when a service is breaking its promise to customers,
whether the alerts still match what was agreed, and what to learn afterwards. This app shows
those three things on one page.

**Live demo: [payments-slo-iac-postmortem-desk-demo.tanglement.ai](https://payments-slo-iac-postmortem-desk-demo.tanglement.ai)**

All numbers and incidents are invented, and nothing connects to a cloud account.

![The reliability targets for three payment services](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-slo-iac-postmortem-desk/docs/main.webp)

## Try it

1. The page opens on **Issuer-gateway timeout shortened in a release**. Card authorization is burning its error budget and its page alert is firing. The other two services are healthy.
2. Press **Database connections exhausted at month-end batch**. Virtual card issuing now fires only the ticket alert: its burn rate sits under the paging line.
3. Go to the second section. It opens on the console change that loosened a page alert, shown as one high-risk update. Press **A one-off alert policy for a retired service still exists in the project.** to see a low-risk removal instead.
4. Open **Generated Terraform** to read the target and alert resources behind the plan.
5. In the third section press **connection-exhaustion** to read its timeline and actions. Then press **Check for blame** on the sample sentence, which names a person. It is flagged with a reason for each phrase.

## What it does

| Part of the page | What it does |
|---|---|
| Are we inside our reliability targets? | Three kinds of month; for each service the measured success, budget left, and page and ticket alerts |
| Is the monitoring that enforces them the same as the code? | A `dev` or `prod` setup, prepared console changes, a plan table and generated Terraform |
| What did we learn, without blaming anyone? | A timeline, contributing factors, what went well and actions with an owner role |
| Check your own write-up | Flags blaming phrases in pasted text of up to 6,000 characters |

## Why it is built this way

- **An alert needs its long and short window at or over the line.** A fault that has ended does not page once the last hour is clean, even if the long average is high. One very bad hour can lift both windows and page.
- **The Terraform and the targets share one list of services.** The generated goals are computed from that list. The limit: each alert's condition is written as a comment, so these files are for reading and could not be applied.
- **Plan differences come from comparing two lists.** The app compares what the code defines with an invented live state and the prepared changes show updates and removals. It does not run Terraform or read a real project.
- **Burn figures in the timeline are computed from the same data as the targets.** The budget and failed request figures in the impact line are computed too. The causes and actions are written in advance.
- **The blame check is a word list.** It flags set phrases, and a plain name such as Dana followed by a verb such as "pushed". It misses other wording and can flag a word that is not a person.

![A post-mortem timeline with its actions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payments-slo-iac-postmortem-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Seeded targets and burn rates]
  A --> T[Infrastructure code and plan]
  A --> P[Post-mortem drafts and blame check]
  S --> P
  S --> T
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Infrastructure code | HCL text for Google Cloud monitoring, built by string formatting |
| Model | None |
| Storage | No database; results are computed on request |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/payments-slo-iac-postmortem-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn sredesk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Alerts:** a page fires when the burn rate, rounded to two decimals, is at least 14.4x over both 6 hours and 1 hour. A ticket fires at 1x over 72 hours and 6 hours.
- **Burn rate:** the share of bad requests in a window, divided by the share the target allows.
- **Data:** 720 hourly points per service from a seeded generator, so a scenario gives the same numbers on each run.
- **Environments:** the `dev` targets are 0.4 points looser than `prod`, and its page alert goes to a different channel.
- **API routes:** `/health`, `/api/scenarios`, `/api/slo/{scenario}`, `/api/iac/hcl/{env}`, `/api/iac/plan/{env}/{scenario}`, `/api/incident/{scenario}` and `POST /api/blameless`, which takes up to 6,000 characters.
- **Limits:** there are no accounts and nothing is saved. The scenarios, console changes and incidents are a fixed set.
- **Not included:** no real monitoring data, cloud calls, state file or Terraform run.
