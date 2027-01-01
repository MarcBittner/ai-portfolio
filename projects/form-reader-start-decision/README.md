# May we start the AI form reader?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://form-reader-start-decision-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A patient support program helps people get a prescribed medicine. Its operations lead has tried an AI that reads sign-up forms, and must say whether everyone uses it from Monday. This page answers for each patient group and writes the one page for the executives.

**Live demo: [form-reader-start-decision-demo.tanglement.dev](https://form-reader-start-decision-demo.tanglement.dev)**

The program, medicine, teams, cases and figures are made up. No AI runs and no form is read on this page.

![The answer for each patient group, today beside the pilot](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/form-reader-start-decision/docs/screenshot.png)

## Try it

1. Press **Check the pilot**. Three groups read **Start**. The free-medicine group reads **Hold**: its patients got their first shipment later.
2. Scroll to **Where the time went**. The step **Approved or aid granted** is marked as the one that grew.
3. Under **What gets done before Monday?** choose **The evening team finishes its training**. The money a month grows. The held group stays held.
4. Choose **A person checks the income papers of the free-medicine group**. The group reads **Too few cases to tell**, with the number of cases missing and the date.

**Show me in 4 steps** walks the same path. **Reset sample data** returns to the first view.

## What it does

| Part | What it does |
|---|---|
| Answer | One sentence, the money a month and a line on which teams start |
| Group table | Today beside the pilot for each group, with Start, Hold or Too few cases to tell |
| Where the time went | Average days in each step for the group that waits |
| Open points | Each with an owner by role and a date |
| Summary | One printed page, with **Copy summary** and **Print summary** |
| CSV link | The group table as a file that opens in a spreadsheet |

## Why it is built this way

- **Each group is judged alone.** The AI reads every form faster, so the overall average of shipped cases improves. In the free-medicine group it marks forms complete although the income page is missing, and those cases go round again.
- **Open cases count.** A young pilot has many unshipped cases. The share shipped by day 14 is a Kaplan-Meier estimate with a Greenwood interval. A cancelled case counts as not shipped.
- **Small numbers never start a group.** Start needs the 90 percent interval wholly above minus 5 points shipped, and wholly below plus 3 points sent back. Hold needs one wholly on the wrong side. Anything else is too few to tell. Cost is shown and never decides.
- **The rule is scored.** It runs on 200 made-up pilots whose harmed groups are known. It started 0 of 265 harmed groups, held 0 of 535 unharmed groups and could not tell for 252. One overall average started 265 of 265 harmed groups.
- **The step is found by code.** The marked step and the open point that names it come from the dated steps of each case, not from a text written ahead.

![The held group, with the step that grew](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/form-reader-start-decision/docs/detail.png)

## Who runs it this way

The build machine could not open these web pages. Their content was checked through search results, and the SciPy text in the installed library.

- Completeness matters as much as speed of arrival: a [paid guest post by a vendor in the trade](https://www.drugchannels.net/2026/09/fixing-front-door-isnt-same-as-fixing.html).
- Leaving unfinished cases out understates the time: [lifelines introduction to survival analysis](https://lifelines.readthedocs.io/en/latest/Survival%20Analysis%20intro.html).
- Kaplan-Meier with Greenwood intervals for such data: [SciPy ecdf](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ecdf.html). The tests compare our figures with it.
- A total can hide what happens in its parts: [Simpson's paradox](https://plato.stanford.edu/entries/paradox-simpson/).
- Looking at each step from order to delivery: [value-stream mapping](https://www.lean.org/lexicon-terms/value-stream-mapping/).
- Deciding whether an AI deployment proceeds, and who can switch it off: [NIST AI RMF playbook](https://airc.nist.gov/airmf-resources/playbook/manage/), MANAGE 1.1 and 2.4.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  G[data.py: seeded cases] --> R[rule.py and km.py]
  R --> P[report.py: sentence, table, summary]
  G --> C[count.py: 200 pilots]
  C --> P
  P --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain JavaScript, HTML and CSS |
| API | Python 3.11, FastAPI, Uvicorn |
| Figures | Python standard library |
| Data | Made in memory from a fixed seed; no database |
| Tests | pytest, ruff, SciPy as the reference |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/form-reader-start-decision
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
PYTHONPATH=src uvicorn formstart.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** nothing a visitor does is stored. The choice travels with each request, so visitors do not affect each other.
- **Data:** about 4,000 cases of today and 1,600 of the pilot, with number, group, team, dated steps, minutes and sent back. No names, birthdays or diagnoses.
- **Cost:** step minutes at [22.50 dollars an hour](https://api.bls.gov/publicAPI/v2/timeseries/data/OEUN000000000000043601303), the 2025 mean wage for medical secretaries. The series could not be opened during the build. Overhead of 35 percent, 1.10 dollars a form and 3 hours a week of checking per group are made up.
- **Tests:** the rule, open and cancelled cases, small numbers, the count, the API and the CSV. The first test of the rule failed against an overall average.
- **Assumptions:** the evening team will do as the day team did. The pilot is compared with all of today's cases.
- **Limits:** the harms in the 200 pilots are clearly larger than the limits, so near-limit harms are not tested. The weekly watch uses the same limits, and one week has few cases, so it can cross them by chance.
- **Left out:** reading forms, uploads, chat, a second pilot, staffing forecasts, sign-in and adjustable limits.
- **Main choice:** share shipped by day 14 with open cases, not average days of shipped cases.
- **Ten times the size:** cases would move to a database and the count would run ahead of time, not at start.
- **Real data:** none is held. A real use would keep case data inside the program's own systems and follow the duties that apply there.
