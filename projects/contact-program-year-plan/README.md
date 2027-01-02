# Two contact programs, one plan for next year

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contact-program-year-plan-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)

A small college pays for two programs that both keep contacts. Which one stays, and what does next year
then cost? The page answers with one plan: the money, the work that has to move, and who decides.

**Live demo: [contact-program-year-plan-demo.tanglement.dev](https://contact-program-year-plan-demo.tanglement.dev)**

The college, its programs, people and prices are made up.

![The plan for next year, with its sentence and the money line by line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contact-program-year-plan/docs/screenshot.png)

## Try it

1. Choose **Keep the admissions program** and press **Make next year's plan**. Next year costs $7,500 less than the budget, and 7 pieces of work must move first.
2. Under **Work that would lose its place**, open **Gift receipts**. It happens only in January. The sign-ins and the file it sends are shown.
3. Choose **Keep the fundraising program** and press the button again. The saving is now $5,450 and 8 pieces must move, among them **Summer music week registration**, which is on no department's list.
4. Choose **Keep both** and press the button. It costs the whole budget and no work has to move.

**Show me in 3 steps** walks through the first three. **Reset sample data** brings back the first visit.

## What it does

| Part of the page | What it gives |
|---|---|
| The sentence | The difference to the budget and how much work must move |
| Money | Every contract and cost, budget beside plan, and the full saving of the year after on its own line |
| Work that would lose its place | Each piece with its department, its month and the records that show it |
| Steps | At most eight, each with a day, who does it and who decides |
| Questions | What the records cannot settle, asked of a named role |
| How far to trust the finding | The same finder counted on 30 practice colleges |

## Why it is built this way

- **Work that comes once a year is not called unused.** The finder joins sign-ins, sent files and department lists over 24 months. With only the last six months it finds 340 of 462 true pieces instead of 432.
- **Missed work is counted and shown.** 30 pieces are still missed. A piece that leaves no record is found only by asking people.
- **A saving starts when the old contract ends.** Added paid places and the cost of moving stand in the same sum.
- **A second part checks the first.** It adds the money again and tests each step from [the written rules](docs/rules.md). It refused 10 of 90 first drafts, which were repaired. In 7 plans the old contract runs one more year.
- **The true lists stay apart.** Only the count reads them, and a test fails if the finder opens one.

![One piece of work with the records that show it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contact-program-year-plan/docs/detail.png)

## Who runs it this way

These pages were read on January 1, 2027, before the build. The build's own network could not open them again.

- A university reviews all its programs by business value and technical fit: [University College Dublin](https://www.ucd.ie/itservices/ea/applicationportfoliomanagement/).
- A university found that custom software development was spread over more than 30 departments, and a new catalog is meant to stop the same thing being bought twice: [University of Oregon](https://news.uoregon.edu/content/effort-consolidate-campus-software-set-begin-fall).
- Duplicate systems and low use are usual signs for retiring, after the owner confirms that nothing depends on the system: [rationalization guide](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/digital-estate/5-rs-of-rationalization).
- Built-in use reports reach back 7 to 180 days in one common software suite ([report periods](https://learn.microsoft.com/en-us/graph/api/reportroot-getoffice365activeuserdetail)) and about 6 months in the other ([data retention](https://support.google.com/a/answer/7061566)).
- Sign-in records are kept 7 or 30 days unless stored elsewhere: [sign-in retention](https://learn.microsoft.com/en-us/entra/identity/monitoring-health/reference-reports-data-retention).
- An example of a contact program's public terms: it renews by itself unless that is turned off before the term ends, with no money back for the rest of a term ([sections 4.1 and 4.2](https://legal.hubspot.com/terms-of-service)).

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> F[finder.py]
  R[(Five CSV files)] --> F --> P[planner.py]
  P <--> C[checker.py]
  G[generate.py] --> R
  G --> X[(30 practice colleges)] --> N[count.py]
  G --> T[(True lists)] --> N
  N --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, uvicorn |
| Records | CSV files read with pandas |
| Page | HTML, CSS and plain JavaScript |
| Tests | pytest and ruff |

No AI model is used: money and days come from rules.

## Run it

Needs Python 3.11.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m yearplan.count
uvicorn yearplan.app:app --port 8080
```

## Technical details

- **Privacy:** nothing a visitor does is stored. The only input is one of three choices.
- **Limits:** a piece of work with no record is missed. The rules, term dates and the $25,000 threshold are made up.
- **Data:** `python -m yearplan.generate` writes the same records and true lists every time, from a fixed starting number.
- **Tests:** they cover the money, the steps, the traps in the records, and the count shown on the page.
- **Assumption:** a program's export says which part each account opened. Without that, sign-ins cannot name a piece of work.
- **Left out:** choosing for every program, uploads, sign-in and sending letters, so that one choice stays easy to follow.
- **Main choice:** fixed rules, so that every line can be traced. The option not taken was a model that reads the records.
- **At ten times the size:** keep the records in a database and make plans in the background, not at each press.
- **People's data:** real records would name people and need legal review. This demo holds only made-up accounts inside its own container.
