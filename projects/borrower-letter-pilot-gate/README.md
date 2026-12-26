# Borrower letter pilot gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://borrower-letter-pilot-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A mortgage servicer wants AI to sort borrower mail. Some letters start a legal deadline, often without
using the legal words. This gate tests the AI's instructions on letters with known answers, and says
whether the pilot may start, on what terms, and what a month would cost.

With no model connected, plain phrase rules read the letters, and the decision holds for those rules only.

**Live demo: [borrower-letter-pilot-gate-demo.tanglement.dev](https://borrower-letter-pilot-gate-demo.tanglement.dev)**

The letters, loans and cost figures are invented.

![The decision Not yet, with the score on practice letters and on held-back letters](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/borrower-letter-pilot-gate/docs/screenshot.png)

## Try it

1. Press **Open the first missed letter**. The borrower disputes a late fee and never writes "error". You see the deadlines nobody would have started. Press **Close**.
2. Press **Teach the sheet from all** 6 missed. Practice misses fall to 0. Held-back misses stay at 7, so the decision stays "Not yet".
3. Press **Turn on the safety net**. Letters with no known wording now go to a person. Held-back misses fall to 3.
4. Press **Open the held-back letters**, then **Teach the sheet from all** 3 missed. The opened letters are practice now, and 16 fresh ones take their place. The decision becomes "Shadow run only", with 49 more letters to pass.
5. Press **Download the playbook**. The file holds the decision, the test, the steps for the desk and the prompt. It also says that no AI model has read these letters yet.

## What it does

| Part | What it does |
|---|---|
| Decision | One of five answers, the reason, and the next step |
| Practice letters | Each letter with its true type, where it was filed, why, and its deadlines |
| Instruction sheet | Definitions and wording for four letter types, and two rules for handing over to a person |
| What a month looks like | Hours, missed deadlines and money for three ways of running the pilot |
| What each change did | The score after each change to the sheet |
| Who reads the letters | Phrase rules, a connected model, or answers pasted from another tool |
| Use your own letters | Labelled letters as CSV, in place of the sample or added to the held-back set |

## How the AI is kept honest

- **Seen letters stop counting as a test.** Opening the held-back set turns it into practice letters and deals the reserve. The limit: the sample has one reserve, and the closed letters are hidden by the page, not encrypted.
- **A quote must be in the letter.** Each answer names a route and copies the words that decided it. If the words are not in the letter, or the route does not exist, a person gets the letter. The limit: a real quote can still support a wrong route.
- **A small clean test is not a pass.** The gate uses the exact 95% upper limit on the miss rate. With no miss in 10 that is 26%, so it allows a shadow run only. The limit: it assumes your test letters look like your real mail.
- **Safe but useless is refused too.** If spot checks and handed-over letters eat the savings, the answer is "Do not build it". The limit: the cost inputs are yours to get right.
- **The page says who read the letters.** With no model, or a failed call, the phrase rules read them. The line "Read by" and the playbook say so. The limit: for pasted answers the page cannot tell which tool wrote them.

![After the guided path: a shadow run is allowed, with the number of letters still needed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/borrower-letter-pilot-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the work] --> A[FastAPI, keeps nothing]
  A --> R[reader.py: phrase rules, prompt, answer check]
  A --> J[judge.py: score, statistics, money, decision]
  A --> C[clocks.py: business days]
  A --> P[playbook.py]
  R -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| AI | Optional OpenAI-compatible gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/borrower-letter-pilot-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn pilotgate.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Model:** set `LLM_GATEWAY_URL`, and `LLM_MODEL` and `LLM_API_KEY` if your endpoint needs them. Letters go out in batches of 8 with 45 seconds for the whole run.
- **Privacy:** your sheet and letters stay in your browser's local storage. The server reads them per request and writes nothing. Asking the model sends the letters to the gateway.
- **Deadlines:** business days skip weekends and US federal holidays. The rules follow 12 CFR 1024.35, 1024.36 and 1024.41 in simple form, without extensions or foreclosure dates.
- **Statistics:** repeated looks at one held-back score weaken it, and the page does not correct for that.
- **Data:** 48 letters in three sets of 16. Own letters: at most 200.
- **Not included:** reading scans, a mailbox connection, sign-in, and legal advice.
