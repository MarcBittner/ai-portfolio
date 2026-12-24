# Change Night Cover Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://change-night-cover-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

A patch goes wrong at night, and the only person who can restore the database is asleep, away or not on
call. This page plans a week of production changes so that somebody on call can undo each one. It also
shows which single step in the team would let more urgent work go.

**Live demo: [change-night-cover-planner-demo.tanglement.dev](https://change-night-cover-planner-demo.tanglement.dev)**

The hosting company, its team, its systems and the advisories are invented.

![The week: one deadline missed, the step that helps most, and who can bring back each system](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/change-night-cover-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Five of 8 changes can go. The critical database patch misses its deadline, because only Ilya can bring that database back and others are on call on its nights.
2. Press **Do this** beside "What helps most this week". Noor practises the restore while Ilya watches. The database patch now goes on Thursday, and the virtual machine hosts wait for a later week, which their deadline allows.
3. Open **Patch Customer database** and set **Your call** to Saturday, "whatever the rules say". The page lists the rules it breaks. Press **Undo**.
4. Open **Team** and press **Sat** for Noor, who is now away. The page says that Noor is on call that Saturday and that somebody else is needed. Press **Undo**.
5. Open **Security advisories**, press **Use the sample text** and **Add them to the week**. A new VPN patch gets a due date and a night.

## What it does

| Part | What it does |
|---|---|
| What helps most this week | Tries recovery drills and swaps of the first on call, and shows the best ones with what they gain and cost |
| Night by night | Who on call could bring back each system, and which change goes when |
| Changes | Who does it, who can undo it, and what stands against each other night |
| Team | Hours, on-call nights, night work and days away |
| Systems and skills | Restore tests, runbooks, change windows and who can do what |
| Security advisories | Turns pasted `dnf updateinfo info --security` output into work with a due date |
| Message | The week in plain words, for the team and for management, with the rules you overruled |

## Why it is built this way

- **A change needs somebody awake who can undo it.** One of the two on call has to know the system alone, or have a runbook that was tried in the last 180 days. Limit: skills are what you enter, not measured.
- **An old restore test counts as none.** Without a restore tested in the last 90 days the change waits. A drill renews the test, the runbook and the second person at once, from Wednesday on. Limit: it assumes the drill succeeds.
- **The plan is searched, not sorted.** The planner compares whole weeks, so one change can move to make room for another. Limit: in a very full week the search stops early, and the page says so.
- **You can overrule it.** A change goes on the night you pick, and the broken rules are listed beside it. Limit: the page does not ask who approved that.

![After the drill: the database patch goes on Thursday](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/change-night-cover-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: the week] --> A[FastAPI]
  A --> P[planner.py: rules and search] --> B
  A --> S[suggest: try each drill and swap] --> P
  A --> V[advisories.py: read dnf text] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Planner and API | Python 3.11, FastAPI, Pydantic |
| Screen | JavaScript, HTML and CSS, no build step |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
cd projects/change-night-cover-planner
pip install -e ".[dev]"
pytest -q
uvicorn nightcover.main:app --port 8080
```

## Technical details

- **Rules for a night:** open change window, no freeze, tested restore, somebody on call who can undo it, a person with the skill and the hours, one customer-facing change a night, and nobody working two nights in a row.
- **What counts as urgent:** a change due this week, or before its system is next open, is worth 100 points, a late one 50, another one due next week 30, the rest 10. The planner looks for the most points.
- **Due dates of patches:** critical 15 days after the advisory, important 30, moderate 90, low 180. They are fixed in `advisories.py`.
- **State:** the browser keeps the week and sends it with each request. The server stores nothing, so a restart loses nothing and visitors do not meet.
- **Limits:** 10 people, 12 systems, 14 changes and one week.
- **Tests:** small weeks with one right answer, worked out by hand.
- **Not included:** sign-in, and links to a ticket, paging or patch system. Budgets and vendor contracts are not covered.
