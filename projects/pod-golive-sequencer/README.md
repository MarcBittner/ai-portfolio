# Pod Go-Live Sequencer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pod-golive-sequencer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Two customer implementations share the same engineers. A pharmacy sends a bad file, and one go-live date is lost.
This app is for the technical lead of both. It shows what holds the date back, tries moves on the plan of both customers, and says which one saves the date and who would pay for the others.

**Live demo: [pod-golive-sequencer-demo.tanglement.dev](https://pod-golive-sequencer-demo.tanglement.dev)**

The implementations, the team, the files and the product codes are invented.

![Juniper misses its go-live by five working days, with the cause and the best move](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pod-golive-sequencer/docs/screenshot.png)

## Try it

1. The page opens on the red headline: Juniper misses its go-live by 5 working days, Cobalt holds. Under **Other moves, tried on the whole plan**, giving the pharmacy work to the second data engineer looks helpful. It leaves Juniper late and makes Cobalt miss its date by 3 working days.
2. Press **See why the file failed**. The row count and the units match the control totals, yet 3 of 6 checks fail. Dispenses sent twice hide the ones that never came.
3. Press **Apply this move**. The mapping is built from the file spec now and retested later. Both dates hold, and the app names the last day for the corrected file: Mon 29 Mar.
4. In **Partner files**, change the date for Pharmacy B to 30 March 2027. Juniper is one day late again. The advice is now to go live without that file, which needs a change request.
5. In the file check, press **Check the corrected file**, then **Accept file and replan**. Every date holds without any move.

## What it does

| Part | What it does |
|---|---|
| Why Juniper is late | The tasks that set the date, from the first cause to go-live, each with what it waits for |
| Best move | The first choice, the last file date it survives, and the other moves with their price |
| Partner files | State and expected date of each file, and whether go-live needs it |
| Check file | Six SQL checks on a dispense file, with the query and the failing rows |
| Who works on what | One calendar row per person, across both implementations |
| Note to the Delivery Director | Dates, cause, hours against the SOW, and what is needed from whom |
| Use your own plan | Four tables as text. Paste your own tasks, people, files and dates |

## Why it is built this way

- **A move is judged on the whole pod.** Each candidate is applied to the full plan and scheduled again, for all implementations. This catches a handover that hurts the other customer.
- **The advice has an order you can read.** First comes a move that keeps the dates inside scope and SOW hours. Then one that needs a change request. Then the least late. When no single move stays inside the contract, the app also tries pairs. It tries moves on the tasks that hold a late date back, so it can miss a better one elsewhere.
- **A late file gets a deadline.** The app moves the arrival date forward day by day until a go-live breaks. The day before that is the one to give the partner. Other open files are taken to come as planned.
- **Matching totals do not prove a file.** The check also compares dispensed units with opening stock plus shipments received. It cannot see a wrong patient or a wrong ship date.

![After the file slips again: the advice changes to a change request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pod-golive-sequencer/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, keeps the plan] -->|plan and moves| A[FastAPI]
  A --> P[Plan check] --> S[Scheduler]
  S --> M[Moves and ranking] --> S
  A -->|dispense file| Q[(SQLite in memory)]
  S --> N[Status note]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| File checks | SQL on SQLite, a new in-memory database for each check |
| Page | HTML, CSS and JavaScript without a build step |
| Tests | pytest, with dates worked out on paper |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/pod-golive-sequencer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn podplan.main:app --port 8080
```

## Technical details

- **Scheduling:** the order of the task list is the priority. A task takes the earliest free days of its person, in whole days, and pauses for work that ranks higher. Weekends, holidays and time off are skipped. A go-live that slips moves to the next Tuesday, Wednesday or Thursday.
- **Price of a move:** a handover adds 4 hours. A retest adds a quarter of the task's hours. Both are fixed values in `src/podplan/moves.py`.
- **Privacy:** the plan and the pasted file stay in your browser's local storage. The server works on them in memory and stores nothing, so a restart loses nothing.
- **Limits:** 80 tasks, 20 people, 30 files, 6 implementations, 5000 rows in a dispense file, and 1 MB per request. At most 700 moves are tried, fewer on a long plan.
- **Not included:** sign-in, a link to a ticket system, file delivery by SFTP, partial allocation by week, and checks for other file types than dispenses.
