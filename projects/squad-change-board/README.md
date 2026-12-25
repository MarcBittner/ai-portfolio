# Squad change board

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A small product team adds features, redesigns them, removes them and fixes bugs, often all
in the same week. This board checks a removal against what depends on it, asks for a named
test before review, and forecasts how long the remaining work will take.

No public demo is running at present, so start it on your own machine with **Run it** below.

The product and its work are invented.

![The board with velocity, product features and four columns of cards](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/squad-change-board/docs/main.webp)

## Try it

Start the app and open port 8080 of your machine.

1. Press **Reset demo**. On the card **Retire SMS reminders (email only)**, press the button that moves it to Doing. A message says the reminder digest email still needs SMS reminders.
2. On the card **Double booking when two people click the last slot**, type a name in **test name**, press **Name test**, then move the card to Review and on to Shipped with its button. Today's velocity bar rises by three points.
3. Press **End the day**. A new day starts, and the days-to-clear figure is worked out again.
4. Under **Add a change**, choose **Removal** and **Reminder digest email**, type a title in **What changes** and press **Add to backlog**. Move the new card to Doing, then Review. The SMS removal can now move to Doing.

## What it does

| Part | What it does |
|---|---|
| Velocity | Points shipped on each recent day, points left and a forecast |
| Product features | Each feature with its version, the sample's open bugs and what it needs |
| Add a change | Puts a new feature, redesign, removal or bug fix in the backlog |
| Board columns | Cards move from Backlog to Doing, Review and Shipped |

## Why it is built this way

- **The server holds the move rules.** The page only sends requests, and forward moves are checked in `board.py`, so a direct API call meets them too. The limit: there is no sign-in, and the API also lets a card move backward.
- **A removal waits for what depends on it.** A removal is stopped on its way from Backlog to Doing while a live feature needs its target, unless that feature's own removal is in Review or Shipped. The check does not run again at shipping, so a removal can ship before the one it relies on.
- **Work needs a named test before review.** Bug fixes, new features and redesigns cannot reach Review without a test name. The name is any text of 3 to 80 characters, and no test is run.
- **The forecast averages earlier days.** Today is left out of the average, so a half finished day does not skew it, though today's shipped points do leave the work remaining. If earlier days shipped nothing there is no forecast. A card sent to Shipped twice through the API is counted twice.

![A removal stopped because another feature still needs it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/squad-change-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| A[FastAPI app]
  A --> R[Board rules]
  R --> M[(In-memory board)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI, served by Uvicorn |
| Page | React 18, built with Vite |
| Data | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Node with npm.

```bash
cd projects/squad-change-board
cd web
npm install
npx vite build --outDir ../src/squadboard/static
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn squadboard.api:app --port 8080
```

## Technical details

- **State:** one board shared by all visitors. It goes back to the sample on restart or **Reset demo**.
- **Columns:** a card moves forward one column at a time. The page offers no backward button, though the API allows the move. Moving back does not undo what shipping changed.
- **Shipping:** a new feature marks its target live, a redesign raises the version and a removal takes the feature out of the live list. A bug fix lowers the target's open bug count, down to zero; adding a bug does not raise it.
- **Forecast:** the history holds at most seven days, today included.
- **Tests:** they cover blocked and allowed removals, the test rule, column order, velocity, the forecast and the API.
- **Not included:** sign-in, several teams and durable storage.
