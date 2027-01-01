# A supplier fails tonight: does the bank's plan hold?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://supplier-down-plan-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A bank depends on outside firms for cards, online banking and the phone line. This page shows
which bank services stop when one of them fails, and whether each is back before customers are hurt.

**Live demo: [supplier-down-plan-check.demo.tanglement.ai](https://supplier-down-plan-check.demo.tanglement.ai)**

The bank, the firms, their papers and the dates are made up.

![The failed supplier, the services that stop and the verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supplier-down-plan-check/docs/screenshot.png)

## Try it

1. Leave **Which firm fails?** on card processing and press **Show what stops**. The plan does not hold, at card payments. The cash machine firm is counted as failing too.
2. Under **Take one decision**, pick **Prepare a second supplier**, keep **Vantry Payments** and press **Put it in the report**. It is refused: it uses the same data centre firm.
3. Change **Second supplier** to **Coldbrook Card Processing** and press **Put it in the report**. The report reads "Switch test not run" and names who owns the next step.
4. Pick **Yes, at this time** and press **Set the clock**. The deadline is Sunday 17 January 2027, 11:40.
5. Press **Reset sample data** to return to the first visit.

The link **Take the 4-step guided tour** walks the same ground.

## What it does

| Part | What it does |
|---|---|
| Which firm fails | Eight made-up suppliers of one small bank |
| What stops, in order | Each service, when it stops, how long customers can be without it, what the plan says and what the last test took |
| Verdict | The plan holds, or does not hold and at which service |
| Take one decision | Accept the risk until a date, demand a new test, or prepare a second supplier |
| Must the supervisor be told | Asks whether the bank has determined an incident, then gives the 36 hour deadline |
| One-page report | Result, what changed, what is still open and who owns it |

## Who runs it this way

US banking agencies publish [guidance on third-party relationships](https://www.govinfo.gov/content/pkg/FR-2023-06-09/html/2023-12340.htm). It asks banks to plan for moving an activity to another firm, to look at suppliers' recovery plans and test results, and at their reliance on subcontractors.

It does not speak of two suppliers sharing one data centre firm. Counting the second one as failed is this app's own rule.

The deadline follows [12 CFR 304.23](https://www.law.cornell.edu/cfr/text/12/304.23), for banks supervised by the FDIC: no later than 36 hours after the bank determines that a notification incident has occurred. [304.22](https://www.law.cornell.edu/cfr/text/12/304.22) defines the term. This is not legal advice.

## Why it is built this way

- **The shared site is found, not written in.** Each supplier's subcontractor list is read, spellings are made alike, and matching data centre firms are counted as down together.
- **The test beats the promise.** Recovery time comes from the test report. The supplier's statement and the bank's plan are shown beside it, each with its line number.
- **Not known is never fine.** A missing test, or one older than 12 months, gives no recovery time, so that service fails. A failed supplier with no current list cannot pass.
- **A decision does not paint the result green.** Accepting the risk or naming a new supplier leaves "does not hold" until a test shows otherwise.
- **The rules are held to answers written first.** Thirty cases are in `cases.json`. The page counts how many still match.

![The second supplier refused and the report to the risk officer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supplier-down-plan-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> R[rules.py: stops, verdict, decision, clock]
  R --> P[papers.py]
  P --> T[(Text papers)]
  A --> C[cases.py: 30 written cases] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | Text files in the image, no database |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/supplier-down-plan-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m downcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** nothing is stored. Each request carries the visitor's choices, and no visitor sees another's.
- **Limits:** typed reasons stop at 200 characters. No typed text is run as code.
- **Tests:** the thirty cases, plus the shared site, the spellings, the quoted lines, the report and the refusals.
- **Assumptions:** the cause of a failure is unknown, so a shared data centre fails with it. Hours run from the moment of failure, in the bank's local time.
- **Left out:** sign-in, scores, heat maps, chat and real suppliers. None is needed to answer the one question.
- **Main choice:** fixed rules over line-based papers. The option not taken is a model reading free-form papers, which would need checking for every figure.
- **At ten times the size:** papers would move to a database, with a person confirming each figure read from them.
- **Data and duties:** there is no personal data here. A real register of suppliers is confidential bank data, kept where the bank keeps it and open to its examiners.
