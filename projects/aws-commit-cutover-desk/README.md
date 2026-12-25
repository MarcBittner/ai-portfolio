# See what a late migration costs against a cloud spend commitment

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-commit-cutover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company has promised to spend a minimum on AWS for three years and is still moving off Oracle.
If the moves run late, it pays Oracle longer and can also pay for promised spend it did not use.
This desk shows that cost and checks each move before it happens.

**Live demo: [aws-commit-cutover-desk-demo.tanglement.dev](https://aws-commit-cutover-desk-demo.tanglement.dev)**

The company, its clients and all figures are invented. Visitors share one demo state.

![Contract years and the cutover board with a slip](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-commit-cutover-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Contract year 2 is $96,858 short on plan. Set **Slip open cutovers by** to **3 months**: it is now $537,858 short, and a banner reports the Oracle renewal of $640,000.
2. In the **Analytics feed** row, tick **Clients notified** and press **Cut over**. The year 2 shortfall falls to $461,858.
3. In the **Points ledger database** row, tick the three empty boxes and press **Cut over**. It is refused, because one bank client has no error budget left.
4. In the **Exception reason** box, type a sentence of at least 10 characters saying who accepted the risk and press **Cut over** again. The renewal banner goes away and year 2 reads $150,142 over.
5. Under **Savings**, press **Apply** on **Right-size over-provisioned client databases**. It is $693,000 on paper and $546,142 off the total bill, and year 2 is short again.

## What it does

| Part | What it does |
|---|---|
| Contract year | For each year, AWS spend against the commitment, Oracle cost, total and budget |
| Cutover board | Each service with its cost, month, four checks, with **Cut over** while on Oracle and **Roll back** in the month it moved |
| Savings | What each saving is worth on paper and what it takes off the total bill |
| Client environments | Cost, availability, response time and error budget left for each client |

## Why it is built this way

- **A saving counts only if the bill falls.** Total cost is AWS spend, plus any shortfall, plus Oracle. Limit: discounts and credits inside a commitment are not modelled.
- **A missing check cannot be overridden by a reason.** The server refuses a cutover while one of the four boxes is empty. Limit: the boxes are ticked by hand and no evidence is checked.
- **A spent error budget needs a written reason.** If a client of the service has below 25% left, its cutover needs a written reason of at least 10 characters. Limit: the words and the person are not checked.
- **The cutover month is paid twice.** The old system stays up until the new one takes the load. Limit: the model counts whole months.

![A refused cutover and the savings table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-commit-cutover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[Forecast and checks]
  M --> D[Invented sample estate]
  M --> S[State in memory]
```

An accepted change returns the whole recalculated state from the server.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | one static HTML file with an inline script |
| Container | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/aws-commit-cutover-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn desk.api:app --port 8000
```

## Technical details

- **Time:** months run from 1 to 36, the sample sits at month 16 and the Oracle term ends at month 24. A service still on Oracle after that adds the renewal to year 3.
- **Slip:** it moves the open cutovers only, and each browser chooses its own value.
- **Rollback:** only a cutover made in the current month can be rolled back.
- **State:** held in memory, so a restart or **Reset sample data** restores it. There is no sign-in.
- **API:** the pages under `/docs` list the JSON endpoints.
- **Not included:** no real billing feed, no AWS account and no database.
