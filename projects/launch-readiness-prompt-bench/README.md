# Launch readiness prompt bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://launch-readiness-prompt-bench-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A partner manager has to judge from a short field note whether a partner team is ready for
a product launch. This app compares three ways of asking a model that question, and shows what a chat coach keeps from a conversation.

**Live demo: [launch-readiness-prompt-bench-demo.tanglement.ai](https://launch-readiness-prompt-bench-demo.tanglement.ai)**

All notes, people and companies are invented.

![Three prompts scored on the same notes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-readiness-prompt-bench/docs/main.webp)

## Try it

1. Press **Run all three prompts**. Each prompt judges the same eight notes. The table shows accuracy, valid format, notes sent with personal data, prompt size, time and a pass or fail gate.
2. Untick **Privacy guards on** and run again. The table now counts four notes as sent with personal data, and the gate fails.
3. Press **Trace a chain**, then **Run**. The loaded note hides an instruction. Read the guard step, the two model steps and the output check.
4. Press **Conversation memory**, then **Send** for each prepared message. The side panel shows the turns kept word for word, the folded memory line and a token count.

## What it does

The app is one page with these tabs.

| Part | What it does |
|---|---|
| Benchmark prompts | Scores zero-shot, few-shot and a two-step chain against labels set by hand |
| Trace a chain | Runs one note you can edit and shows its steps |
| Conversation memory | A coach chat with a token budget slider and a view of what was kept |

## How the AI is kept honest

- **The three prompts are scored on the same labelled notes.** The gate asks for valid answers, no personal data and at least 75% accuracy. The limit: there are eight invented notes, so a single answer moves accuracy by more than ten points.
- **With the guards on, the benchmark and trace remove some personal data before the model call.** Rules replace common email addresses, some long numbers and four known names spelled as stored. The limit: other names, lower-case names and phone numbers with dots pass, and the coach chat has no guards.
- **The output check looks for a label in the answer text.** If it finds none, the result shows as rejected. The limit: it takes the first match, even inside another word, so "unready" reads as ready.
- **A trace step answered by the offline stand-in says so.** The limit: the accuracy table counts stand-in answers like model answers.

![The memory panel after the prepared messages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-readiness-prompt-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> E[engine.py: run a prompt]
  E --> P[policy.py: redact and check]
  E --> T[templates.py]
  A --> C[context.py: memory window]
  E --> L[llm.py] --> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | React and TypeScript, built with Vite |
| API | Python, FastAPI, Pydantic |
| Model | A chat completions gateway |
| Tests | pytest, TypeScript type check |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node. In the test step, expect two memory budget failures.

```bash
cd projects/launch-readiness-prompt-bench
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
cd web
npm install
npm run build -- --outDir ../src/promptbench/static --emptyOutDir
cd ..
uvicorn promptbench.api:app --port 8080
```

Open port 8080 on your machine. Set `LLM_GATEWAY_URL` to use a model. It has to accept a chat request with no key and no model name.

## Technical details

- **Injection:** the guard removes phrases like "ignore previous instructions". Other wording is not caught.
- **Token counts:** estimates from word counts.
- **Cache:** benchmark runs answered live are kept in memory and shared between visitors, by prompt, note and guard setting.
- **Chat memory:** held in the server's memory for up to 200 sessions. A conversation can go over its token budget, which is why two tests fail.
- **Privacy:** what you type goes to this app's server. With a gateway set, that text or a redacted copy goes on to the model.
- **Not included:** sign-in, saved runs and real partner data.
