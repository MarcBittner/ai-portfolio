# Why did my build miss the cache?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://build-cache-miss-explainer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A developer changes one line and the software build takes minutes again. Someone in support has
to say why and whether anything can be done. This app finds the line where the build stopped
reusing earlier work, suggests a change when one of its known fixes applies, and writes the reply.

**Live demo: [build-cache-miss-explainer.demo.tanglement.ai](https://build-cache-miss-explainer.demo.tanglement.ai)**

The tickets and customers are invented. Step times are sample estimates.

![A ticket with the step where the cache broke and the time saved by the fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/build-cache-miss-explainer/docs/main.webp)

## Try it

1. The first ticket is already open. The cache breaks at line 3, so packages are installed again, and the fix takes the estimate from 3 min 37 s to 2 min 2 s.
2. Press **Slow since we stamped the commit SHA into the binary**. A build argument near the top rebuilds what follows, and the fix moves it down.
3. Press **A README typo triggers the full test step**. The fix adds lines to `.dockerignore`.
4. Press **Dependency bump took a long time (is that a bug?)**. No change is advised: the input really changed.
5. In the Dockerfile box, turn a `RUN` into "RNU" and press **Explain this build**. The error names the line.

## What it does

| Part | What it does |
|---|---|
| Tickets | Five invented complaints, each with a Dockerfile and the files the commit changed |
| Dockerfile and commit | Editable Dockerfile, changed files, changed build args, ignore file and a cold runner switch |
| Step by step | Each step marked cached or missed, with a reason for each miss |
| Fix | Suggested changes, and a diff when the Dockerfile text differs |
| Reply to the customer | A reply written by code, with **Reword with a language model** |

## How the AI is kept honest

- **Code decides what missed and why.** A simulator walks the Dockerfile and picks the cause. The model is only asked to reword the reply. The limit: it simulates the layer cache and runs no build.
- **A model draft with unknown digits is dropped.** The reply written by code is shown instead, as it is for a draft over 160 words. The limit: runs of digits are compared one by one, digits from the customer's message are allowed, and the wording can still change the advice.
- **No change is an answer.** When steps miss and no listed fix is found, the reply says the cache is working as intended. The limit: it knows only the fixes listed below.

![A dependency bump where no fix is advised](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/build-cache-miss-explainer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Dockerfile and commit] --> S[Cache simulator]
  S --> F[Candidate fixes replayed]
  F --> R[Reply from template]
  R -->|optional| M[Model gateway]
  M --> C[Number and length check]
  R --> P[Page or terminal]
  C --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Simulator | Plain Python, no Docker daemon used |
| Page | One static HTML file |
| Model | Optional, behind a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/build-cache-miss-explainer
pip install -e ".[dev]"
pytest -q
uvicorn cachewhy.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before the last line to enable rewording.
The same analysis runs from a terminal:

```bash
python -m cachewhy Dockerfile --changed src/api/billing.ts
```

It prints each step and the reply, and a diff when the Dockerfile text differs. It reads `.dockerignore` beside the Dockerfile.
`--arg` names a changed build argument and `--cold` means an empty runner.

## Technical details

- **Fixes it knows:** share the cache between runners, ignore noise files, install dependencies before a plain `COPY .`, and move a changed build argument down. That last one looks only for the argument's name, so a value passed on through `ENV` can end up declared too late.
- **Covered:** relative `COPY` and `ADD` sources, build args used in `RUN` or `ENV` (one per `ARG` line), copies between stages named in the same letter case, ignore patterns and cold runners. **Not covered:** cache mounts, heredocs and args used in `FROM` or `COPY`. Pattern matching only approximates Docker's.
- **Input:** the web page accepts a Dockerfile of up to 8000 characters.
- **Model:** the app sends no key and no model name, so the gateway must supply both.
- **Privacy:** pressing the reword button sends the gateway the customer message and the draft reply, which can quote a Dockerfile line and file names. An incoming `x-visitor-id` header goes along.
- **State:** nothing is stored and there is no sign-in.
