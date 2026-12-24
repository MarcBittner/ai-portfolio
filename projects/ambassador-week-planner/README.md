# Ambassador Week Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ambassador-week-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company introduces an AI assistant and lets volunteers in each department help their colleagues.
If the launch message goes out before those ambassadors are ready, people ask for help and find
nobody. This planner shows who can get the message this week, and which few hours of work bring in
the most people.

**Live demo: [ambassador-week-planner-demo.tanglement.dev](https://ambassador-week-planner-demo.tanglement.dev)**

Both companies, their people and their numbers are invented.

![The week's plan for a freight company, with the departments that must wait](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ambassador-week-planner/docs/screenshot.png)

## Try it

1. Read the first line: 2 of 8 departments can get the message now, and 4 hours of work bring in 4 more. In the table, Finance has all 6 ambassadors, but their agreed hours cover 18 of 20 sessions.
2. On the first step, a call to a silent ambassador, press **Did not work**. The plan turns: Customer Service waits, Human Resources and Legal come in instead.
3. Press **Undo last step**, then tick **Must go** for Legal. IT drops out to pay for it. Set **My hours** to 5 and nobody has to wait.
4. Press **Write the message** on a step for a text you can send.
5. Press **Fill in the current one to edit**, change a line, and press **Load this directory**. Only the program on the screen changes.

## What it does

| Part | What it does |
|---|---|
| Your week, in this order | Steps with their hours. **Done** and **Did not work** change the plan |
| Who waits for a later message | The reason, and what the cheapest way in would take |
| Departments | Ambassadors on paper, really ready, and the sessions their hours allow. Press one for its people, its sign-off and its open question |
| Use your own directory | Reads a directory pasted from a sheet, names the lines with faults, and says which departments it does not mention |
| The rules behind this | Ambassadors per 100 people, attendance, seats and hours, all editable |

## How the AI is kept honest

- **The plan uses no model.** A search picks the departments with the most people for your hours. A test compares it with a brute-force search on 150 small random programs. It assumes that each step works, until you say it did not. With hundreds of departments the search can stop early, and the screen says so.
- **One percent on paper is not enough.** Ambassadors count when their manager approved, their training is complete and they were active in the last two weeks. Their agreed hours must also cover the sessions.
- **Names stay in the browser.** The server gets the kind of message, the dates and the hours. The browser puts names, departments and questions into the text afterwards.
- **A model's text is checked.** With `LLM_GATEWAY_URL` set, a language model words the message. If it leaves out a name, the date or the agreed hours, or adds a number in digits, the standard text is shown and the screen says why. Tone is not checked, so read it before you send it.
- **A changed message needs a new sign-off.** A department whose wording changed after its sign-off waits until somebody signs again. You set that state yourself; the planner does not compare the texts. A department that is new in your directory starts without a sign-off.

![The plan after a call that did not work](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ambassador-week-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[Directory pasted from a sheet] --> R[Rules and plan in the browser, TypeScript]
  R --> U[React screen]
  U -->|kind, dates, hours| F[FastAPI]
  F -->|optional| M[Language model]
  F -->|text with gaps for names| U
```

## Stack

| Layer | Choice |
|---|---|
| Plan and screen | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest and pytest |

## Run it

Needs Node 22 and Python 3.11, or Docker.

```bash
cd projects/ambassador-week-planner/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn weekplan.main:app --port 8080
```

Or with Docker, from `projects/ambassador-week-planner`:

```bash
docker build -t week-planner .
docker run --rm -p 8080:8080 week-planner
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the work is kept in the browser tab. A server restart loses nothing of it, and visitors do not see each other's plans.
- **Dates:** answers are asked for by the last working day before the message. Public holidays are not known.
- **Borrowing:** a department lends only what it can spare today. At most two people go to the same department.
- **Tired ambassadors:** above 4 hours in both of the last two weeks, one of the two coming weeks stays free.
- **Starting values:** half an hour for a call and two for a shared catch-up session are assumptions, not measurements.
- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT`.
- **Limits:** a pasted directory has at most 1000 rows.
- **Tests:** rules worked out by hand, the plan against brute force, the directory reader, and the check on model texts.
- **Not included:** sending messages, sign-in, surveys, a calendar, and a live link to a sheet or chat.
