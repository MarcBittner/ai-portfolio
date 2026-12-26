# Turned-away Caller Recheck

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://turned-away-caller-recheck-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An injury law office turns callers away all day: too old, your own fault, not hurt. Some of those
reasons are wrong, and nobody looks again until the filing deadline has passed. This app reads each
turned-down call again, shows who should be called back, and says how many days are left.

**Live demo: [turned-away-caller-recheck-demo.tanglement.dev](https://turned-away-caller-recheck-demo.tanglement.dev)**

All callers, calls and lawyer's answers are invented. It is not legal advice.

![The list of turned-away callers, the most urgent first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/turned-away-caller-recheck/docs/screenshot.png)

## Try it

1. Press **Open the most urgent call**. The caller fell "about a year ago" in Tennessee, where the limit is one year. The page shows which days leave the case alive. Enter January 12, 2026 and press **Use this answer**. The verdict turns to **Call back**, with 15 days left.
2. Go back and open **Corinne Vasquez-Hale**. "March 2023" falls on both sides of a change in Florida law. March 24 is still in time, March 25 is not. Try both.
3. Open **Try to fool the check** and press **Run this answer**. A made-up wrong model answer is refused, line by line, and the verdict does not move.
4. Press **Reset sample data**, then set **Call backs per day** to 1. The page says Renata Quill is called too late, and that you need 2 a day.
5. Open **Test results**. Change **Wrong turn-downs you allow** from 0 to 1, and **Not on its own yet** turns to **Within the limit you set**.

## Screens

| Screen | What it does |
|---|---|
| Today | The turned-down calls in three groups, with days left and a call back day |
| Check a call | The same check on a transcript you paste |
| Test results | 40 labelled past calls: found, missed and read for nothing |
| Deadline rules | The table for six states, with the source of each entry |

## How the AI is kept honest

- **The model points, code reads.** The model may only return a fact's name, a line number and the caller's words. Code works out the date from those words. The limit: a model can still point at the wrong true sentence.
- **A quote must be real.** It is refused when the line does not contain it, when intake said it, or when the words do not state that fact. Plain rules then fill the gap. The limit: the word lists are short, so an unusual phrase is refused too.
- **A turn-down stands only when each reading agrees.** "In March 2023" is tried as 31 days. If one of them leaves the case open, the caller gets a question. "My lawyer says he can't help me" gets a question too. The limit: a wrong date, taken from an older accident, is not doubted.
- **The misses are on the page.** Plain rules found 16 of the 17 wrong turn-downs in the test set. They missed a caller who first spoke of an older crash. The limit: one author wrote the calls, the answers and the rules.
- **The screen says who read the call.** Without a model, or when it fails, plain rules read it and the page says so. The limit: it does not say how sure the model was.

![A call answered with one date, and a wrong model answer refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/turned-away-caller-recheck/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the visitor's answers] --> A[FastAPI]
  A --> R[reader.py: quotes to facts]
  A -. optional .-> M[Model gateway]
  M -. line and quote .-> R
  R --> J[judge.py: each reading tried]
  Y[rules.yaml] --> J
  J --> P[plan.py: call back days]
  J --> S[score.py: labelled calls]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | YAML files, no database |
| AI | Optional OpenAI-compatible gateway, called with httpx |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/turned-away-caller-recheck
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest -q
uvicorn recheck.main:app --app-dir src --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to use a model, and `LLM_MODEL` and `LLM_API_KEY` if it needs them.

## Technical details

- **Privacy:** the server stores no transcript, answer or decision. They stay in the browser, and a pasted call is gone on reload. Before a model call, the caller's known name, phone numbers, email addresses and social security numbers are masked. Other names are not.
- **Scope:** vehicle crashes and falls in six states. Deaths, medical care, work injuries and other states go to a lawyer. No lawyer has checked the table.
- **Dates:** a deadline on a weekend is not moved. Call back days are Monday to Friday, and holidays are not skipped.
- **Limits:** a transcript may have 20,000 characters and 400 lines. Model calls stop at `LLM_DAY_CAP` a day, 400 by default.
- **Handoff:** `docs/handoff.md` names the owner of each part, the baseline to take and how to add a state.
- **Not included:** sign-in, a link to a phone or case system, speech to text, and sending messages.
