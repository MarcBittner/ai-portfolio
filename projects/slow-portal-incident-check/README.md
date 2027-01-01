# Slow client portal: incident or not, and whose

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://slow-portal-incident-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Financial advisors say the client portal is slow. Is it an incident, whose is it, and may a release go out
tonight? This page answers from half an hour of request records.

**Live demo: [slow-portal-incident-check.demo.tanglement.ai](https://slow-portal-incident-check.demo.tanglement.ai)**

Every record, team, promise and figure is made up.

![The verdict, the call chain and the report for a slow portal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slow-portal-incident-check/docs/screenshot.png)

## Try it

1. Press **Check this half hour** (Tuesday, 9:00). It is an incident. The portal shows the errors, but they start two calls behind it, in trading orders.
2. In **Report for executives**, press the underlined number of failed portal pages. You see those request lines.
3. Under **May we release a new version tonight?**, keep **documents** and press **Ask to release**. It is refused: going back to the old version was never tried.
4. Press **Try the way back now**. The release is let through.

The other three half hours are a spike that is over, a slow leak, and 3 failures in 10 requests at 3 AM.

## What it does

| Part | What it does |
|---|---|
| Verdict | Incident, ticket or nothing |
| Where it starts | The call chain, the starting service and its owner |
| Report | One page by code, with figures that open records |
| Release | Allowance left, way back tried, someone on duty |
| How often is the answer right? | The count over 40 labelled half hours |
| Start over | Back to the first visit |

## Who runs it this way

- [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), SRE Workbook: an SLO is a promise such as "99.9 of 100 succeed"; the burn rate is how fast its allowed failures are used. The page uses its table: 14.4 times over 1 hour and 5 minutes, or 6 times over 6 hours and 30 minutes, wakes someone; 1 time over 3 days and 6 hours opens a ticket. The table is for 99.9, applied here to 99.5 and 99 too.
- [Example error budget policy](https://sre.google/workbook/error-budget-policy/): once a service has used more than its allowance over the past four weeks, it halts releases, except urgent and security fixes. This page is stricter while a page is open, and has no exception path.
- [Managing incidents](https://sre.google/sre-book/managing-incidents/): the book declares an incident if a second team is needed, customers see it, or an hour of work has not solved it. This page uses the alert windows instead.

## How the AI is kept honest

- **Rules decide, the model only words.** The verdict, origin and release answer come from code. The page shows recorded answers of a Claude model.
- **Unknown figures are refused.** Code drops a sentence with a figure that is not in the records. A true figure used wrongly would pass.
- **A recording fits one set of figures.** If the figures change, the wording is not shown.

## The hard rules

- **A finished spike wakes nobody:** long and short windows must be over, and the last 5 minutes still failing. That last condition is ours, added after the first count scored 35 of 40.
- **A slow leak does wake:** 9 failed sign-ins in 1000 never give more than 4 failures in one minute, but exceed the 6 hour limit.
- **A page needs 20 failed requests** (our choice). That causes the one miss in 40: a sign-in outage at 3 AM.
- **The origin is found, not stored:** each service's own failures and slowness are compared with a week before.

![A request line by line behind a figure in the report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/slow-portal-incident-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> G[records.py: made-up requests and totals]
  G --> R[rules.py: windows, origin, release]
  R --> P[report.py: report and figures]
  P --> W[wording.py: recorded answers, figure check]
  R --> S[scores.py: 40 labelled half hours]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | Made in memory from a fixed seed, no database |
| Alerts | A [Prometheus rule file](src/portalcheck/static/slo-burn.rules.yml) with the same windows |
| Tests | pytest, ruff, `promtool check rules` and `promtool test rules` |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer. Without `promtool` on the path, its two tests are skipped; `ci.sh` downloads it.

```bash
cd projects/slow-portal-incident-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m portalcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in and no typed text. What a visitor mends stays in their browser tab.
- **Limits:** four half hours, five services, one promise each. Alerts on the page are judged at the end of the half hour.
- **Data:** the half hour and the week before are request lines. Older time is kept as five-minute totals.
- **Tests:** hard cases, release checks, figure check, records and the count.
- **Assumptions:** calls in a trace run one after another, and each service has one owning team.
- **Labelled cases:** same author as the rules; one broke a limit its description said it kept, and was corrected after the first count.
- **Left out:** chat, a timeline, charts and paging, because the job here is the decision.
- **Main choice:** fixed rules decide. A model deciding was not taken, because its answer could not be traced to records.
- **At ten times the size:** records would be counted as they arrive, in a metrics store running the rule file.
- **Data and law:** this demo holds no personal data and keeps nothing on the server but made-up records. A real version's request records could hold client data. A registered investment adviser would then fall under [Regulation S-P, 17 CFR 248.30](https://www.law.cornell.edu/cfr/text/17/248.30): safeguards, and notice to affected people within 30 days of learning of unauthorized access.
