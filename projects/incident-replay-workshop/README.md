# On-call practice by replaying an incident

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://incident-replay-workshop-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![Pydantic](https://img.shields.io/badge/Pydantic-e92063)

Teams learn on-call badly from slides. Here you take a page for a failing service, choose what to do, and watch what each choice costs. Then you turn your run into a review, a talk outline or a workshop guide.

**Live demo: [incident-replay-workshop-demo.tanglement.dev](https://incident-replay-workshop-demo.tanglement.dev)**

All services and numbers are invented.

![A paged incident with its error chart, response buttons and timeline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-replay-workshop/docs/main.webp)

## Try it

1. With **Checkout is failing after a release** selected, press **Declare the incident**, **Check recent deploys** and **Read the error logs**. The timeline shows a release just before the errors. At minute 15, 2.22% of the month's error budget is spent.
2. Press **Roll back the last release**. The card title starts with "Resolved", at minute 23, with 3.13% of the budget spent.
3. Open "3. Turn it into a lesson" and press **Post-incident review**. It lists what helped, and that no status update was posted.
4. Open "2. Automate the response" and untick **Check evidence before changing anything**. On two of the three incidents the workflow is now slower than the scripted response by hand.
5. Open "1. Run the incident", choose **Search is timing out** and press **Add more servers**. The burn rate climbs from 120× to 180×.

## Screens

| Screen | What it does |
|---|---|
| Run the incident | Shows the page, four running figures, an error chart, the response buttons and a timeline |
| Automate the response | Compares a workflow with a scripted response by hand for three incidents, with three switches |
| Turn it into a lesson | Writes a review, a talk outline or a workshop guide from a resolved run, with a copy button |

## Why it is built this way

- **A timeline is computed from your list of choices.** The page sends the list, and the server replays it minute by minute without storing it. The same list on the same incident gives the same timeline. Limit: the list lives in the page, so a reload starts over.
- **One change resolves each incident.** Some others do harm: a database failover raises errors for a while, and on the search incident more servers raise them until the fix. Limit: these effects are fixed multipliers written by hand, not a model of a real system.
- **The workflow's evidence check can be switched off.** It then rolls back the last release whatever the incident, and on two of the three that does not help. Limit: with the check on, the workflow does not work out the cause. It is handed the right fix for each incident.
- **Lessons are templates, not model output.** They are filled from the run, the review and talk also use a written cause, and the server refuses to write one for an unresolved run. Limit: the advice is a few set sentences.

![The automated workflow compared with a response by hand](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/incident-replay-workshop/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[One HTML page] --> API[FastAPI]
  API --> Sim[Replay]
  API --> Flow[Workflow]
  API --> Teach[Lesson templates]
  Flow --> Sim
  Data[Three incidents] --> Sim
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web | FastAPI, Pydantic, Uvicorn |
| Page | One HTML file, no build step |
| Storage | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/incident-replay-workshop
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn replay.app:app --port 8080
```

Then open port 8080 on your machine in a browser.

## Technical details

- **Privacy:** there is no sign-in and no database. A run is sent to the server to be replayed or written up.
- **Limits:** a run sent to the server holds at most 30 actions. In the page, a button switches off after the server answers, so a quick double click can count an action twice. After the incident is resolved, the server skips actions that look or change.
- **Figures:** the error budget is for a 30-day month at a 99.9% target. The page arrives at minute 5.
- **Code:** `src/replay/sim.py` replays choices, `src/replay/workflow.py` builds the automated response and `src/replay/teach.py` writes the lessons.
- **Tests:** they cover which change resolves each incident, adding servers and restarting on search, the unchecked workflow and the three lesson formats.
- **Not included:** real monitoring or paging connections, saved runs or sign-in.
