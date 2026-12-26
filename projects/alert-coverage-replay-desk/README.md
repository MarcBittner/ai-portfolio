# Where round-the-clock alert coverage breaks

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://alert-coverage-replay-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For a director of security operations with analysts in several countries. Critical alerts can wait at one hour of the day while the monthly total looks fine. This page replays four weeks of alerts against the roster, shows that hour and its cause, and finds the cheapest safe change.

**Live demo: [alert-coverage-replay-desk-demo.tanglement.dev](https://alert-coverage-replay-desk-demo.tanglement.dev)**

The company, its people, the alerts and all prices are invented.

![One day across three sites, with the hour when alerts wait and the cheapest change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-coverage-replay-desk/docs/screenshot.png)

## Try it

1. Read the dark bar: 16 of 216 critical alerts were opened late, while 99.2% of all alerts were on time. The chart shows why: the **Patch deadline review** takes the whole India shift off the queue.
2. Press **Apply this plan**. The review and one shift move, at no cost. Every target is met, and somebody is always on the queue.
3. Press **US clocks go forward**. India and Mexico keep theirs, so a gap opens between the US evening and the India day. One change closes it.
4. Press it again to switch it off, then **Half again as many alerts**. Now the cheapest plan needs the agent. It says how many real alerts the agent would have closed. Three hires without it cost more and still miss the targets.
5. Press **Write the note for leadership** and copy it. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| One day across the sites | Shifts, other work, people and late alerts on one clock |
| What to change | The cheapest mix of up to three changes, with its result in the replay |
| Each change on its own | The changes that help most, with their cost |
| What the agent may close | Evidence for each alert rule, and whether it is enough |
| Change the roster and the targets | Shifts, meetings, time zones, service levels and prices |
| Use your own alert log | Takes a pasted table or a CSV file |

## Why it is built this way

- **It replays the log instead of averaging it.** The most severe alert goes first, then the oldest. An analyst finishes the alert in hand, also after the shift ends. The limit: there are no skill levels and no breaks.
- **Sites keep their own clocks.** Shifts are stored in local time and moved to UTC with the browser's time zone data. The limit: one offset holds for the whole log, and a clock change does not move the alerts.
- **The agent needs proof for each rule.** It may close alerts of a rule only if the highest likely miss rate, at 95% confidence, is under your limit. With a limit of 1% that takes 299 cases without a miss. Critical alerts stay with people. The limit: the proof comes from the same weeks that are replayed.
- **The price of the agent is shown in real alerts.** A plan that uses it says how many real alerts it would have closed in this log, next to the best plan without it.
- **The search is wide, not complete.** It tries each change alone, then pairs of the useful ones, then a third on the best pairs. A better mix may exist. At equal cost, the plan with the least empty time wins.

![After the US clocks change: the new gap, its cause and the change that closes it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-coverage-replay-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Alert log and roster] --> R[replay.ts: minute by minute]
  R --> C[Late alerts and their cause]
  L --> E[evidence.ts: what the agent missed]
  E --> A[advise.ts in a web worker]
  R --> A
  A --> P[Plan, cost and note]
  S[FastAPI] -->|page files only| B[Browser]
  B --> L
```

## Stack

| Layer | Choice |
|---|---|
| Replay and page | TypeScript, React 19, Vite, a web worker |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest and pytest |
| Container | Docker |

## Run it

Needs Docker.

```bash
cd projects/alert-coverage-replay-desk
docker build -t alert-coverage-replay-desk .
docker run -p 8080:8080 alert-coverage-replay-desk
```

Then open http://localhost:8080. The tests need Node 22 and Python 3.11:

```bash
cd projects/alert-coverage-replay-desk
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** the replay runs in your browser. The roster is kept in its local storage. A loaded log is gone when the page closes.
- **Log columns:** `time`, `rule`, `severity`, `minutes`, `real` and `agent`. A time without a zone is read as UTC.
- **Costs:** a hire is a price for each year and site. The agent costs a price for each closed alert, scaled to a year. Moving a shift or a meeting counts as free.
- **Agent sample:** an analyst still gets one in ten of the alerts the agent closes.
- **Limits:** 40,000 alerts and 62 days. The form cannot add sites or shifts.
- **Tests:** small queues were worked out on paper. Random logs are also replayed analyst by analyst, and both must agree.
- **Not included:** sign-in, live links to an alert or ticket system, public holidays and labor rules. No AI model is called: the agent's verdicts are part of the log.
