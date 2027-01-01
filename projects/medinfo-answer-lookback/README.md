# Medical answer look-back desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://medinfo-answer-lookback-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An AI assistant answers doctors' questions about a medicine. One answer gave a dose that was no longer approved,
and the doctor's message held a side effect that nobody passed on. This desk starts the reporting clock,
finds who else got the wrong dose, and tests which fix stops it without breaking another country.

**Live demo: [medinfo-answer-lookback-demo.tanglement.dev](https://medinfo-answer-lookback-demo.tanglement.dev)**

The medicine, the approved texts, the dates and the conversations are invented. This is not medical advice.

![The review queue with a side effect, its clock and a wrong dose](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medinfo-answer-lookback/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. MI-2221 is open, with 6 h 20 min left to report a hospital stay. Press **Hand to drug safety**.
2. Press **Find everyone who got this**. Of 12 answers from the same approved response, 6 were wrong when sent. The time line shows why the same words were right in Germany a week earlier.
3. Read the corrections and press **Approve the corrections**.
4. Press **Delete superseded versions**. It is refused: two answers in Canada, where the old version is still approved, would become wrong. Press **Serve the version in force**. It passes.
5. Press **Close the deviation**. The record appears, with cause, reach, corrections and the refused fix.

## Screens

| Screen | What it does |
|---|---|
| Review queue | Lists open reports by time left, then wrong answers by class, and shows each answer beside the approved text |
| Look-back | Shows who got a wrong answer, why, which fix holds, and closes the deviation |
| Check your own | Checks a pasted message and answer, against the sample texts or your own |
| Approved responses | Shows which version is in force in which country, and since when |

## How the AI is kept honest

- **An answer is judged by its own country and day.** Each sentence is matched to the approved text in force there, then doses, grades, percentages, times and the advised action are compared. What it cannot place is marked for a person to read. The limit: this is word matching, so it can still pass a wrong answer or flag a right one.
- **A fix is replayed before it counts.** The 24 questions run through the search again as if asked today. A fix passes when it cures this cause and harms no other answer in the log. The limit: where the served text changes, the replay assumes the assistant repeats it correctly.
- **The clock starts when the assistant got the message.** You can set 1 business day or 24 hours. The limit: public holidays are not known, and the rules can miss a side effect in unusual words.
- **A model can add a finding, not remove one.** A model finding is kept when its quote stands in the message. The screen says whether you see the rules alone or the rules and a model. The limit: a real quote can still be misread.
- **The server refuses to close early.** It asks for the open reports, the corrections and a passing fix. A reviewer can set a finding aside with a written reason. The limit: there is no sign-in, so the record names no person.

![The refused fix, with two answers in Canada newly wrong](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medinfo-answer-lookback/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, decisions in the browser] --> A[FastAPI]
  A --> S[safety.py: reports and clock]
  A --> C[compare.py: answer against approved text]
  A --> D[desk.py: look-back, replay, closing]
  D --> R[search.py: BM25 search]
  D --> C
  A -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Search | BM25, written in Python |
| Model | Optional, through `LLM_GATEWAY_URL` with httpx |
| Tests | pytest, Vitest, ruff |

## Run it

Needs Python 3.11 and Node 22. No database and no key.

```bash
cd projects/medinfo-answer-lookback
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
cd web
npm ci
npm test
npm run build
cd ..
python -m uvicorn lookback.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** pasted text is checked in memory and not stored. With a gateway set, **Ask the model too** sends the doctor's message to it.
- **Limits:** one product, English text, 4,000 characters for a message. The sample time is fixed at 5 October 2026.
- **Data:** `approved.json` holds the versions and dates, `log.json` the conversations. A test checks that the search serves what the log says was served.
- **Tests:** expected verdicts were worked out by hand first.
- **Assumptions:** the classes and the correction dates are sample house rules. Your own procedure decides.
- **Left out:** sending reports or letters, a link to a content system, sign-in.
- **Main choice:** fixed rules decide and a model only adds. A model as judge would read wording better, but its verdict could change between two audits.
- **At ten times the size:** store conversations in a database and index claims by approved response.
- **Duties:** real messages hold health data. They need access control, a retention period and a data protection agreement before use.
