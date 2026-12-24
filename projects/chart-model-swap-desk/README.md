# Chart Model Swap Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://chart-model-swap-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A language model reads patient notes and answers clinical questions. A cheaper, faster one is on offer. Is it as safe?
This desk finds the charts where the two disagree, gives a clinician only those to read, and stops when the rest
cannot change the verdict. Each question gets its own decision.

**Live demo: [chart-model-swap-desk-demo.tanglement.dev](https://chart-model-swap-desk-demo.tanglement.dev)**

The patients, notes, models, answers and prices are invented.

![The swap: three clinical questions with a verdict and a reason for each, the saving and the limits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chart-model-swap-desk/docs/screenshot.png)

## Try it

1. **The swap** shows 56 disagreements in 1,800 answers. Press **Read the first chart**. The note and the rule appear, and the page hides which model said what.
2. Answer **No**, then press **Read on with the sample reader's answers**. After 18 of 20 charts the verdict is **Keep the current model**: 7 harmful misses by the candidate alone, 1 by the current model alone. The word "planned" is in all 7 of its misses.
3. Press **Next question** and read on the same way. The nursing question moves to the candidate after 11 of 22 charts. The therapy question stays, because 600 charts are too few to clear it.
4. Press **Open the release note**. It holds the decision in words, the model for each question, and the judged charts as new test cases.
5. On **The swap**, set **More harmful misses you accept in 1,000 charts** to 20. One question moves, another needs more reading, and the page warns that the limit was changed late. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| The swap | Verdict and reason for each question, the monthly saving, your limits and prices |
| Read charts | One note at a time, with the rule, until the verdict is fixed |
| Release note | The decision in words, the routes as JSON, the judged charts as test cases |
| Your own answers | Takes both models' answers as a table, by paste or file |

## How the AI is kept honest

- **A clinician decides who was right.** Neither chart model is trusted, and no third model grades them. The reader does not see which model gave which answer until the verdict is fixed. The page hides it, but the data in the browser holds it.
- **A cheaper model must prove it is safe.** It moves only when the cautious end of the estimate is under your limit. "Not shown to be safe" is a verdict of its own, and it says how many charts would settle it if the rates hold.
- **Stopping early does not bend the test.** Reading stops when each way the unread charts could turn out gives the same verdict. A later change of the limit can open it again.
- **A language model may only point.** If one is connected, it marks sentences to look at first. Code drops a quote that is not in the note word for word. Without a model, a fixed word list marks the note, and the page says so.
- **The comparison has a blind spot.** A mistake that both models make on the same chart is not seen. The page and the release note say this.

![The verdict on the first question, with the count behind it and the word its misses share](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chart-model-swap-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, desk kept in the browser] -->|answers, limits| A[FastAPI]
  A --> E[Engine: bounds, verdict, next chart]
  E --> R[Reasons, routes, release note] --> B
  B -->|one note| M[Marks]
  M -->|if connected| L[Language model]
  L --> C[Quote check] --> B
  M -->|if not| W[Fixed word list] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, httpx |
| Page | TypeScript, React 18, Vite |
| Data | No database: the browser keeps the desk |
| Model | Optional, through a chat completions address |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/chart-model-swap-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
export LLM_GATEWAY_URL=... LLM_GATEWAY_KEY=... LLM_MODEL=...   # optional
python -m uvicorn swapdesk.main:app --port 8080
```

## Technical details

- **Harmful miss:** the wrong answer that hurts the patient, set for each question. The other wrong answer costs staff time and is counted apart.
- **Switch:** Tango's score interval for paired answers, one-sided, at the sureness you choose.
- **Keep:** an exact sign test on the charts where only one model made the harmful miss.
- **Next chart:** the desk picks the side whose answer is expected to leave the least to read.
- **Privacy:** the server keeps no copy of the notes. A connected model receives the note on the screen, so do not paste text about real patients.
- **Limits:** yes or no questions, 8 of them, 300 disagreements each. The charts must be a random sample. One reader, so a misread chart is not caught. Each question is tested alone.
- **Model limits:** 300 calls an hour for all visitors, 12 seconds each.
- **Not included:** running the two chart models, sign-in, a connection to a patient record.
