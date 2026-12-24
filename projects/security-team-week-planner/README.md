# Security Team Week Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-team-week-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)

A security engineering manager has more design reviews, findings and projects than the team can do.
This app proves where the team is short, picks what should give way, and says who has to agree.
When a leader says no, it plans again and shows the price of that no.

**Live demo: [security-team-week-planner-demo.tanglement.dev](https://security-team-week-planner-demo.tanglement.dev)**

The team, the work and the prices are invented.

![The shortage, the work behind it and what to settle today](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-team-week-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The team is 5 engineer-days short by Tue 26 Jan. Six pieces of work need two people. No project is among them, so pausing projects alone will not fix it.
2. Under **Settle today**, find the request to send the AI assistant review to the vendor. Press **They said no**. Three launches now have to move by a week and one project pauses.
3. On the request to move the launch of the AI assistant, press **They said no**. The plan now asks for a later fix date on the card form finding.
4. On that request, press **They said no**. The AI assistant review misses its date. The page lists why every way out is closed: two refusals, one option that does not help, and a red line against a light review.
5. Press **Reset sample data**. Under **Team and rules**, open **Senior cloud security engineer**, tick **AppSec** and press **Save and plan again**. The vendor is no longer needed.

## What it does

| Part | What it does |
|---|---|
| Headline | Names the people, the work and the date where the days run out |
| Settle today | Requests grouped by leader, each with the effect of a no, a note to copy, and overdue fixes to escalate |
| Who does what | One owner for each piece of work, by week |
| The work | Findings, design reviews and projects. Edit a row, add one, or paste a table |
| Team and rules | Skills, days away, prices, promises, and the case for one more engineer |

**Download decision record** saves what was agreed, refused and escalated, with the reasons, as a Markdown file.

## Why it is built this way

- **Data sets the priority, the scanner adjusts it.** A finding starts from the data behind it. Reach, scanner severity and active attacks move it up or down. In the sample, a "critical" on a build server is P3 and a "medium" on the card form is P2.
- **The shortage is a proof.** The app looks for a group of people and a date where the work only they can do is more than the days they have. No timetable can fix that, so something must give.
- **Prices are open, red lines have no price.** Each way out costs points, and one point is one paused project day. You can change the prices. No price allows a light review of card data, a later date for a P1, or a pause of audit evidence.
- **The best plan is checked twice.** An integer program finds the cheapest plan. Separate code then lays the work out day by day and rejects a plan that misses a date. Tests compare the result with trying every combination.
- **A fix is not done at hand-over.** Our part is due early enough for Engineering to finish. If that date has passed, the finding is escalated even when the team has room.

![A refused request and the plan that follows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-team-week-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: React, input kept in local storage] -->|setup and answers| A[FastAPI]
  A --> R[rules.py: priority and red lines]
  R --> P[plan.py: ways out and shortage]
  P --> S[solver.py: integer program]
  S --> C[solver.py: day-by-day check]
  C --> N[notes.py: requests and record] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Solver | SciPy `milp`, NumPy |
| Front end | TypeScript, React 18, Vite |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 or later and Node 22.

```bash
(cd web && npm ci && npm run build && npm test)
pip install -e ".[dev]"
pytest -q
uvicorn weekplan.main:app --app-dir src --port 8080
```

Or with Docker: `docker build -t week-planner . && docker run -p 8080:8080 week-planner`

## Technical details

- **Privacy:** the server stores nothing. Your input stays in your browser and is sent only to be planned, so visitors do not see each other's changes.
- **Limits:** 40 pieces of work, 12 people, 8 weeks, 200 KB a request. The solver gives up looking after about 15 seconds. If the plan is not proven best by then, the page says so.
- **Input:** pasted tables may use commas, semicolons or tabs. Good rows are offered, bad rows are listed with the reason.
- **Rules:** the card data rules are modelled on PCI DSS 6.3.3 and 12.8. They are a simplified house policy, not compliance advice.
- **Model limits:** one person owns each piece of work and can put it down and pick it up. Engineering's own workload is not checked. The vendor is assumed to have enough people.
- **Not included:** sign-in, sending the notes, and links to a ticket system or scanner.
