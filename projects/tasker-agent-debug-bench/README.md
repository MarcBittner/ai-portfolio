# Tasker Agent Debug Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tasker-agent-debug-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)

An AI agent reads tasking memos and sends each one to an office with a due date. Sometimes it
finishes without an error and the date is wrong. This bench finds the step that made the mistake,
tries each repair on every test memo, and blocks a release that would make any memo worse.

**Live demo: [tasker-agent-debug-bench-demo.tanglement.dev](https://tasker-agent-debug-bench-demo.tanglement.dev)**

All memos, offices and answers are invented.

![Test memos on the left, the broken step of one memo on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tasker-agent-debug-bench/docs/screenshot.png)

## Try it

1. The page opens on **TM-101**. The office was told 29 January, the right suspense is 21 January. The error shows in step 4, but step 1 made it: it missed the amendment in paragraph 4.
2. Under **Take the last date in the memo**, press **Try this repair**. TM-101 is repaired, but TM-102 and TM-103 are now **Broken by draft**. The button reads **Release blocked**.
3. Press **Try this repair** under **An amended suspense replaces the earlier one**. Nothing is broken now, but **TM-104** says **Hidden fault shows**. It was right only by luck: two errors gave the same date.
4. Open **TM-104** and press **Try this repair** under **Count working days, skip weekends and federal holidays**.
5. Press **Release this build**. Build 1.4.1 gets a change log and a solution design. TM-108 and TM-112 are listed as known issues. **Go back to 1.4.0** undoes the release.

## Screens

| Screen | What it does |
|---|---|
| Test memos and release check | Always visible: each memo's result, what the draft changes, and what blocks it |
| Debug a memo | All five steps with three answers each, the memo with both dates marked, and the repairs |
| Agent settings | Every prompt clause, rule and office name, and the prompt the model gets |
| Test your own memo | Paste a memo, correct the agent, and keep it as a test memo |
| Released builds | Change log and solution design as Markdown, and the way back |

## How the AI is kept honest

- **The step that shows the error is not blamed.** Every step runs twice: on what the run gave it, and on the right input. Only a step that fails on the right input is at fault.
- **Luck is not a pass.** A step can be right in the run and wrong when tested alone. The bench marks that memo **Right by luck**.
- **A repair is a tested change.** The bench tries single changes to the faulty step, keeps those that repair it, and counts what each does to all memos.
- **Model answers are checked against the memo.** Dates and office names must be in the text, and the suspense must be one date or time limit. The one exception is the fixed 10-day guess, when that setting is chosen. A refused answer is replaced by the rule-based reader, and the screen says why.
- **The release is decided on the server.** It runs all memos again and answers 409 if one got worse or a memo that must be held would go out. A build tested with the live model also needs every memo read by the model.

![A hidden fault that a correct repair brought to light](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tasker-agent-debug-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page: draft, memos, builds] -->|each request carries them| A[FastAPI]
  A --> D[Bench: diagnose, repair, release]
  D --> R[Step 1: read the memo]
  D --> S[Steps 2 to 5: date, office, plan, release or hold]
  R -->|Live model| M[OpenAI-compatible endpoint]
  R -->|no model, or answer refused| L[Rule-based reader]
  M --> C[Checks against the memo] --> D
  L --> D
```

## Stack

| Layer | Choice |
|---|---|
| Agent and bench | Python 3.11, FastAPI, Pydantic |
| Model call | httpx to any OpenAI-compatible endpoint |
| Page | TypeScript, React 18, Vite |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t tasker-agent-debug-bench .
docker run -p 8080:8080 tasker-agent-debug-bench
# with a model: add -e LLM_GATEWAY_URL=https://your-endpoint (and LLM_MODEL, LLM_API_KEY if it needs them)
```

## Technical details

- **Two readers:** the page starts with the rule-based reader, so everyone sees the same failures. **Live model** under **Step 1 is read by** sends the same clauses to the model as a prompt.
- **Privacy:** drafts, builds and pasted memos stay in the browser and travel with each request. The server writes none of them to disk. Checked model answers stay in memory under a hash until a restart. With **Live model** on, the memo goes to that endpoint.
- **Dates:** written dates, Zulu date-time groups in US Central time, and working days with federal holidays.
- **Limits:** 30 memos of 6,000 characters, 40 offices, 900 model calls an hour. The rule-based reader does not understand "extended by 5 days". Repairs change one setting at a time.
- **Tests:** the sample answers were worked out by hand. Tests cover the diagnosis, the hidden fault, refused releases, wrong input, and a model that lies, fails and returns.
- **Not included:** sign-in, free-text prompt editing, and sending tasks to a real system.
