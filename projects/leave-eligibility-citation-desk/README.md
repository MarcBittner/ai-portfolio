# Leave eligibility answers with the rule behind them

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://leave-eligibility-citation-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

An employee writes in their own words why they need time off. This app reads the facts,
applies the leave rules and shows the rule behind each result. Some requests, such as one with a
missing fact, go to a leave specialist with the reason.

**Live demo: [leave-eligibility-citation-desk.demo.tanglement.ai](https://leave-eligibility-citation-desk.demo.tanglement.ai)**

All requests are invented. The rules are simplified summaries of public law, not legal advice.

![An answer with each rule, its citation and the words it came from](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leave-eligibility-citation-desk/docs/main.webp)

## Try it

1. Press **New baby, California**. It is answered. Each rule shows Met or Not met, a citation and the words used.
2. Press **Hours right at the limit**. It goes to a person, because "about 1,260" is close to the 1,250 hour line.
3. Press **Headcount not mentioned**. Under **2. Specialist review**, enter 75 for the headcount and a name in **Your name**, then press **Confirm and answer**. The entry appears in **Review log**.
4. Press **Turns an aunt into a parent** under **3. Try to fool it**. The claim is refused.
5. Press **Run the labelled cases**. A table shows results by kind of case. Below it is the request that went to a person without needing to.

## What it does

| Part | What it does |
|---|---|
| Pick a request | Six sample messages |
| The employee writes | Your own message, checked with or without a model |
| Specialist review | Confirm missing facts and, if the case is still open, write the decision |
| Try to fool it | Three made-up claims about sample messages |
| How accurate is it? | Runs labelled requests through the built-in reader |
| Review log | Specialist entries, shared by all visitors |

## How the AI is kept honest

- **A model fact needs a quote from the message.** Code checks that the quoted text appears in the message before using it. The limit: that does not prove the quote says what the model claims, so "14 weeks" can pass as 14 months and produce an answer.
- **A disagreement goes to a person.** When a model value passes the quote check and differs from the built-in reader's, no answer is given. The limit: a fact only the model found has nothing to disagree with, and the specialist step does not compare again.
- **The score counts wrong answers.** The labelled cases pass when none is answered wrongly and the made-up claims are refused. The limit: they test the built-in reader, not the model, and it does not understand "not".

![A request sent to a specialist, with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leave-eligibility-citation-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> R[Built-in reader] --> Q[Rules and routing]
  A -->|optional| M[Model gateway] --> C[Quote check] --> Q
  Q --> O[Answer or specialist]
  O -->|specialist entry| L[Review log in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Synthetic requests, state in memory |
| AI | An optional chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/leave-eligibility-citation-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080. To use **Check with the model too**, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions` before starting. The app sends it no key and no model name.

## Technical details

- **Privacy:** recent runs and the review log are held in memory. The log is shared by all visitors, so do not type real names. The model button sends your message and network address to the gateway.
- **Rules:** federal FMLA is checked, and California or New York rules are added for the one state the app settles on.
- **Data:** the sample and labelled requests are written in the source.
- **Checks:** `python -m gate.evaluate` exits with an error when the gate fails.
- **Main routes:** `/api/run`, `/api/resolve`, `/api/audit`, `/api/eval` and `/health`.
- **Limits:** a message is at most 1500 characters. The built-in reader knows ten state names and fixed phrasings.
- **Not covered:** pregnancy disability leave, military family leave, intermittent leave, leave already used this year and most state programs.
