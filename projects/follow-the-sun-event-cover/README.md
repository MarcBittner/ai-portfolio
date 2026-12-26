# Event night cover for a two-city technology team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://follow-the-sun-event-cover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

A service desk in Los Angeles and London looks like cover around the clock. But Los Angeles goes home at 17:00 and London starts at midnight Pacific, and that is when the arenas are full. This app shows the head of technology operations which events run with nobody there to fix a fault, and which shifts to move.

**Live demo: [follow-the-sun-event-cover-demo.tanglement.dev](https://follow-the-sun-event-cover-demo.tanglement.dev)**

All venues, events, staff, rates and incidents are invented.

![The week with event nights and the hours in which nobody is on shift](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/follow-the-sun-event-cover/docs/screenshot.png)

## Try it

1. Read the first screen. On Saturday from 18:00 two events run with no service desk on shift. Press **Plan the cover**. The list names each move with its price and what goes wrong without it.
2. Press **Compare the ways**. The week is planned again with no budget limit, one more late night, and one more person.
3. Press **Replay the incidents**. Last month's 16 incidents run through the old roster and through the plan. With the roster, 1 of 11 event incidents is fixed before the event ends. With the plan it is 9.
4. Press **Agree this plan**, then **Report the absence**. The gap comes back. Press **Repair the plan** to see who to call. Earlier days stay as agreed.
5. Press **Clock-change week**. The United States has moved its clocks and the United Kingdom has not, so London starts an hour later and the plan changes.

## What it does

| Part | What it does |
|---|---|
| The week | Seven nights, each with its events and three lanes: desk, network and lead |
| Your limits | Extra pay, late nights per person, hours of rest, and what a late change must save |
| The moves, and why each one | The new shift, its price and the gap that opens without it |
| What stays open | The risk you accept, by night, and desk handovers without an overlap |
| What would close the rest? | Money, a looser rule or one more person, side by side |
| Note for the director of operations | The moves and the open risk as text to copy |
| Use your own week | Tables for events, roster and incidents that you can edit or paste over from a spreadsheet |

## Why it is built this way

- **One unit for each kind of gap.** People-hours at risk are the people who depend on an empty seat times the hours it is empty. The limit: it does not say how likely a fault is.
- **The planner does not mark its own work.** SciPy's solver picks the moves in `planner.py`. The risk and the price on the screen come from `rules.py`, which has no solver. A test compares a small week with a search through all its rosters. The limit: both files use the same rules, so a wrong rule is wrong in both.
- **Each reason is a test.** The app takes a move away, counts the risk again and shows the gap that opens. The limit: moves are tested one at a time, not in pairs.
- **A repair respects people who were already told.** After you agree a plan, each change has to save 5,000 people-hours by default. Days before the absence are locked. The limit: it does not know who has already left home that day.
- **The incidents are kept away from the planner.** The replay is a separate check. The limit: the replay assumes that a person can work on several incidents at once.

![The repaired plan after somebody is out, with who to call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/follow-the-sun-event-cover/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: holds the week and the plan] --> A[FastAPI: main.py]
  A --> M[model.py: checks input and tables]
  A --> R[rules.py: clocks, seats, risk]
  A --> P[planner.py: chooses moves]
  A --> I[replay.py: runs incidents]
  P --> R
  I --> R
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript with no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Planner | SciPy `milp` with NumPy |
| Clocks | Python `zoneinfo`, half-hour steps in UTC |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/follow-the-sun-event-cover
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn nightcover.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server stores no week. It keeps up to 60 recent answers in memory until a restart.
- **Search time:** the server makes one plan at a time, so a second visitor waits. The risk search stops after 10 seconds, and the page then says that a better plan may exist. Among equally safe plans it takes a cheap one, not always the cheapest.
- **Limits of the model:** two cities, three teams, fixed shift shapes, at most 40 people and 40 events. Pay rules are simple percentages. The rest rule does not count a night on call.
- **Outside the week:** the shifts just before and after it are taken from the roster as it stands.
- **Not included:** sign-in, sending the note, reading a real roster or ticket system.
