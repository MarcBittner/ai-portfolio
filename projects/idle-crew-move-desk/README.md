# Idle Crew Move Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://idle-crew-move-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A crushing crew that finishes early stands idle while the job calendar still shows it as busy. This
app compares the calendar with machine hours and logged tons for 21 crews. It then plans which crew
goes where next. An approved move is booked, and the crews it touches are told.

**Live demo: [idle-crew-move-desk-demo.tanglement.dev](https://idle-crew-move-desk-demo.tanglement.dev)**

The crews, jobs, readings and prices are invented.

![Five crews stand still while the calendar shows them as busy, with the moves that end it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/idle-crew-move-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Five crews stand still, which costs $37,500 a day. Four moves are worth $118,016 over two weeks.
2. Set **Crew hauls a day** to 3. Crew 07 now loads out today and the plan is worth $125,516. Set it back to 2.
3. Press **Let a dispatcher change the calendar**, then **Approve and tell the crew** on the first move. The page says **Nothing was written.** and shows what changed. Press **Read the calendar again** for a new plan.
4. Tick **Lose the next answer from Teams** and approve the first move. The calendar is saved, but nobody knows if the crew was told. Press **Send again**: the post had arrived, and it is not posted twice.
5. In the crew list press Crew 18, then **Swap the two machine records**. Crews 18 and 19 turn out to be on plan.

## What it does

| Part | What it does |
|---|---|
| Moves to make, by load-out day | Crew, job, day, worth, reasons, and why another job lost |
| What decides the plan | Crew hauls a day and three costs, and what one more haul would be worth |
| Calls to make first | Which crew to phone, and what to ask |
| What the calendar says, and what the machines say | Eight days of engine hours and ten days of bookings for each crew. Press a crew for the values |
| Written and sent | A log of bookings written and crews told |
| Morning message for Teams | The morning summary as an Adaptive Card to copy |

## Why it is built this way

- **Silent is not idle.** A machine without a reading for the last working day becomes a phone call, not an idle day. Limit: a unit that sends wrong hours is believed, unless its meter runs backwards.
- **Finished needs two witnesses.** A crew is free when 98 percent of the tons are logged and the engine stands. If the engine still runs, the page asks about extra work. Limit: tons typed in late make a crew look busy for longer.
- **Hauls limit the plan.** `plan.py` compares combinations of moves for the crew hauls of the next five working days, and counts hauls already booked. Limit: one haul is one crew on the road for one day, so trucks are not counted one by one. After 60,000 tries it stops, and the page says so.
- **A move carries its full price.** Extra haul miles, idle days of the crew that gives a job away and late starts are taken off. Limit: the four numbers under **What decides the plan** are guesses until you set them.
- **A newer calendar wins.** Each booking has a version. If one changed since it was read, the whole move is refused. Limit: the calendar here is a table in your browser, not a real one.

![The refused move, with the booking that changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/idle-crew-move-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: tables, calendar, posts] --> A[FastAPI]
  A --> T[tables.py: read and check CSV]
  T --> Q[(model.sql: SQLite views in memory)]
  Q --> C[check.py: what each crew is doing]
  C --> P[plan.py: moves, hauls, costs]
  P --> B
  P --> W[write.py: versions, crew messages]
  W --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Data model | SQLite views with window functions, one row per crew and day |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/idle-crew-move-desk
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn movedesk.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores no table. The browser tab keeps your tables and sends them with each request, so a restart loses nothing.
- **Your own data:** press **Use your own exports** to edit six CSV tables or read them from files. A wrong line is named.
- **Pace:** the finish day uses the mean of the last five days with logged tons.
- **Limits:** 60 crews, 4,000 rows a table, 900 KB. Working days are Monday to Friday, without public holidays. Road miles are straight miles times 1.2, and a haul covers 400 a day.
- **Two weeks:** worth is counted over ten working days. A day with nothing booked counts as idle, also at the end.
- **Tests:** small plans were worked out by hand. The search is compared with trying each combination of the sample.
- **Not included:** links to real systems, sign-in, permits, crew skills and machine sizes.
