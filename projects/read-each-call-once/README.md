# Read Each Call Once

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://read-each-call-once-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Five product teams each send the same phone call to a model, with five prompts. The company pays
five times, and the teams do not agree whether the caller booked. This app is for the person who
owns the shared AI platform. One read finds the facts, each team keeps its own meaning as a short
rule, and no change goes out that breaks a team already on it.

**Live demo: [read-each-call-once-demo.tanglement.dev](https://read-each-call-once-demo.tanglement.dev)**

All calls, teams, labels and prices are invented.

![One call with its facts marked, and what each of five teams makes of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/read-each-call-once/docs/screenshot.png)

## Try it

1. Press **Start here: read this call once, for all teams**. The facts are marked in the call. Three teams can move. **Follow-up texts** cannot, because it would text a caller who asked for no more contact.
2. Press **Release it**. The model bill falls from $441 to $208 a day.
3. Press **Try version** 2. It fixes Follow-up texts, but it is held: three calls that were right would turn wrong for two other teams.
4. Press **Try version** 3, then **Release it**. Four teams share one read, for $141 a day.
5. Under **Build a new feature on the same read**, enter a name and the rule `callback_wanted and not agreed_time`. It answers for all 24 calls with no new read.

## What it does

| Part | What it does |
|---|---|
| Call and answers | The facts with the lines that carry them, and each team's answer and what it sets off |
| Who can move | Each team's own prompt against the shared read, on 24 labelled calls |
| Model bill | Five own reads against one shared read, for your calls a day and call length |
| Build a new feature | A rule over the facts, answered at once and protected from then on |
| Change the shared read | Your own wording for a fact, tested on every team |
| Read a call of your own | A pasted call, with every team's answer |

## How the AI is kept honest

- **Facts are shared, meanings are not.** To Ad reporting, booked means a time was agreed. Agent scoring also wants the visit fee paid. On 6 of the 12 calls where teams disagree, their meanings really differ. The app separates that from a prompt that misread the call.
- **A total is not enough.** With version 1, Follow-up texts is right on 21 of 24 calls, as many as with its own prompt. It stays blocked, because one of its mistakes is a text to somebody who refused contact.
- **A release is judged by what each team loses.** Version 2 is right more often for Follow-up texts, but one lost call for a team already on it holds the release. The server refuses it too, not only the page.
- **A yes needs its quote.** Code looks for the model's quote in the line it names, spoken by the right person. Without it the fact is unsure, and a rule that hangs on it goes to a person. A model's no to "no more contact" is checked against a list of phrases.

![A version that is held, with the wrong answers it would give to two teams](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/read-each-call-once/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[Call text] --> H[Card numbers removed]
  H --> M[Connected model, optional]
  H --> P[Listed phrases]
  M --> Q[Quote check]
  Q --> F[Seven facts]
  P --> F
  F --> R[One rule a team]
  R --> G[Release check on 24 labelled calls]
  G --> B[Browser keeps the state]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Rules | A small parser with yes, no and unsure |
| Screen | TypeScript, React, Vite |
| Model | Optional: a chat completions address in `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/read-each-call-once
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
uvicorn callread.main:app --app-dir src --port 8080
```

Then open http://localhost:8080. `LLM_MODEL` and `LLM_API_KEY` are optional.

## Technical details

- **Without a model:** the listed phrases read the calls, and the page says so. With a model, a button reads all 24 calls with it, and the same release check runs on those answers. If it fails on a call, the phrases take over for that call.
- **Privacy:** card numbers written in digits are removed before anything reads the call. The server keeps no call. The browser holds the state, so a restart loses nothing.
- **Bill:** tokens times price. **How the bill is worked out** lists the sample prices.
- **Live routing stays out:** it needs its answer during the call, and the shared read comes after it.
- **Limits:** 24 labelled calls are few. A real check needs more. The seven facts are fixed, because a new fact needs new labels. The teams' own answers are invented, not live prompts. Card numbers spoken as words are not found.
- **Not included:** sign-in, live calls, writing to other systems. The version in use is a JSON download with its prompt, answer schema and rules.
