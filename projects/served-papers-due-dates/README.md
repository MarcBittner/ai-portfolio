# Served papers, due dates

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://served-papers-due-dates-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
![Claude](https://img.shields.io/badge/Claude-recorded_readings-D97757)

The other side in a lawsuit sends papers, and each starts a clock. This app lists what is due and by when,
shows the sentence behind each day, and waits for a lawyer to approve it.

**Live demo: [served-papers-due-dates-demo.tanglement.dev](https://served-papers-due-dates-demo.tanglement.dev)**

Firms, people, the case and the papers are made up. Not legal advice. Federal rules only; a court's own local
rules are not covered.

![The list of due dates with the stopped AI date on top](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/served-papers-due-dates/docs/screenshot.png)

## Try it

1. Press **Find the dates**. Five lines appear, February 16 to June 14, under a framed line: the AI read February 19.
2. On the first line press **Show in the paper**, then open **How it was counted**.
3. Press **Approve all five**.
4. Under **What arrives next?** choose **The court moves the trial to August 9**. You read "3 dates moved, 2 stand. 3 need your approval again."
5. Press **Signed in: Firm A**. The other firm sees one line, none of your approvals. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Email card | Opens each paper as plain text |
| Find the dates | Checks the reading, counts, lists by date |
| What arrives next? | Adds a later order or email |
| Approve | Approves one exact result |
| Signed in | Demo switch between two firms, not a sign-in |
| Tour | Four steps |

## How the AI is kept honest

- **It reports facts, code counts.** The reading returns event, day, number of days, direction, way of delivery and the exact words, checked against a fixed schema. An unknown field or missing quote gets one retry, then the line goes to the lawyer. Its own date is only compared.
- **Words must be in the right paper.** The day of service counts only from the certificate, never from the letter's heading. Only a court order moves the schedule. A sentence about another case number is ignored.
- **What code cannot decide, it does not.** No way of delivery, email without written consent, two service days or "two more weeks": the lawyer sees both days, earlier first.
- **A later paper is a new entry.** Old states stay readable. Only lines whose result changed lose their approval. A stale tab gets HTTP 409 with the new day.
- **The count is tested.** 40 test bundles hold 82 hand-written dates. A separate second counter checks the counted ones. Wrong dates shown as settled: 0. Right dates held back: 0. The model's own dates were wrong 3 times: one state holiday, two after a trial move. 12 bundles were put away; no code was changed for them.

A Claude model recorded the readings on January 2, 2027 from `data/prompt.md` and the papers. No model is
called while the app runs. The February 19 mistake was planted for the demo and is not counted.

![The sentence a date comes from, marked in the paper](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/served-papers-due-dates/docs/detail.png)

Note: June 19, 2027 is a Saturday, and federal offices take Friday, June 18. Rule 6(a)(6) names
"the day set aside by statute for observing" the holiday, so this app treats June 18 as a holiday. No
sample date depends on it.

## Who runs it this way

Court calendars that work dates out from rules, and again when a key date moves, are common in law firms. The
build machine could open only the last address below. The rules rest on web search results and on notes made
from these pages on January 1, 2027.

[Calendaring](https://www.mycase.com/blog/mycase-rules-based-calendaring-is-here/) · Rules
[6](https://www.law.cornell.edu/rules/frcp/rule_6), [36](https://www.law.cornell.edu/rules/frcp/rule_36),
[26](https://www.law.cornell.edu/rules/frcp/rule_26), [29](https://www.law.cornell.edu/rules/frcp/rule_29),
[16](https://www.law.cornell.edu/rules/frcp/rule_16), [5](https://www.law.cornell.edu/rules/frcp/rule_5) ·
[Holidays](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/) ·
[A database per customer](https://developers.cloudflare.com/d1/) ·
[Firm from the session](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html) ·
[Fixed answer schema](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> S[(SQLite per firm)]
  A --> M[matter.py]
  R[Recorded readings] --> C[checks.py] --> M
  M --> N[counter.py]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Service | Python 3.11, FastAPI, SQLite |
| Tests | pytest, ruff |
| Container | `python:3.11-slim` |

## Run it

Needs Python 3.11; Node 22 only to rebuild the page in `web/`.

```bash
cd projects/served-papers-due-dates
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m duedates   # http://localhost:8080
```

## Technical details

- **Privacy:** a random cookie names a temporary folder with one file per firm. At most 200 visits are kept, oldest removed first, and a restart removes all.
- **Between the firms:** no request names a firm. A test asks every case address as the other firm with the first firm's ids: 11 requests, all 404.
- **Limits:** one case, holidays for 2027 only. Other years go to the lawyer.
- **Assumptions:** an order's day stands as written. A courier needs written consent to add three days.
- **Left out:** new clients, conflict checks, state and local rules, drafting, mail, calendar export, chat, sign-in, uploads, billing.
- **Main choice:** the model reads and code counts. Not taken: letting the model give the date.
- **Ten times the size:** sign-in, managed databases, queued model calls, holidays per court and year.
- **Data and duties:** made-up data, in the container. Real papers would bring confidentiality and data protection duties.
