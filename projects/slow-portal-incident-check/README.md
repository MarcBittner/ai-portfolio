# Slow client portal: incident or not, and whose

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://slow-portal-incident-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Financial advisors say the client portal is slow. Whoever runs production must decide whether that is an
incident, which team owns it, and whether a release may still go out tonight. This page answers from half an
hour of request records.

**Live demo: [slow-portal-incident-check-demo.tanglement.dev](https://slow-portal-incident-check-demo.tanglement.dev)**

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
| Verdict | Incident, ticket or nothing, from each service's promise over 30 days |
| Where it starts | Follows the call chain to the service that got worse against the week before, and names its owner |
| Report | One page written by code, with figures that open their records |
| Release | Three checks: allowance left, way back tried, someone on duty |
| How far to trust it | 40 made-up half hours with the answer written first, and how many the rules got |
| Reset sample data | Reloads the page as on the first visit |

## Who runs it this way

These public pages were opened while building.

- [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), SRE Workbook: an SLO is a promise such as "99.9 of 100 succeed". The burn rate says how fast the allowed failures are being used. Its table pages on 14.4 times over 1 hour and 5 minutes, or 6 times over 6 hours and 30 minutes, and tickets on 1 time over 3 days and 6 hours. The table is for 99.9; this page applies it to 99.5 and 99 too.
- [Example error budget policy](https://sre.google/workbook/error-budget-policy/): it halts releases, except urgent and security fixes, while a service is over its allowance for four weeks. This page is stricter while a page is open, and has no exception path.
- [Managing incidents](https://sre.google/sre-book/managing-incidents/): the book declares an incident if a second team is needed, customers see it, or an hour of work has not solved it. This page uses the alert windows instead.

## Why it is built this way

- **A spike that is over wakes nobody.** A long and a short window must both be over the limit, and the last 5 minutes must still be failing. The 5 minute condition is our own: the first count scored 35 of 40, with three finished spikes still paging.
- **A slow leak does wake.** Sign-in failing 9 in 1000 shows in no single minute, but the 6 hour window is over 6 times its allowance.
- **A few failures at night wake nobody.** A window needs 20 failed requests. The workbook says low traffic needs another approach; 20 is our choice. It is also the one miss in 40: a sign-in outage at 3 AM.
- **The origin is found, not stored.** For each request, code subtracts the time spent in called services, and counts slowness or failures that are the service's own. It compares that share with the same hour a week before.
- **A model only words the report.** The page shows recorded answers of a Claude model. Code drops a sentence with a figure that is not in the records. It checks figures only, so a true figure used wrongly would pass.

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
- **Tests:** the hard cases, the release checks, the figure check, every figure's records and the count over 40.
- **Assumptions:** calls in a trace run one after another, and each service has one owning team.
- **Labelled cases:** one author wrote them and the rules. One case broke a limit it was described as keeping, and was corrected after the first count.
- **Left out:** chat, a timeline, charts and paging, because the job here is the decision.
- **Main choice:** fixed rules decide. A model deciding was not taken, because its answer could not be traced to records.
- **At ten times the size:** records would be counted as they arrive, in a metrics store running the rule file.
- **Data and law:** this demo holds no personal data and keeps nothing on the server but made-up records. A real version's request records could hold client data. A registered investment adviser would then fall under [Regulation S-P, 17 CFR 248.30](https://www.law.cornell.edu/cfr/text/17/248.30): safeguards, and notice to affected people within 30 days.
