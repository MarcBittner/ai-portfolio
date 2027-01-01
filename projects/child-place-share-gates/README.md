# Does the family helper share where a child is?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://child-place-share-gates-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A family's AI helper reads messages and can act. One message tells it to share where a child is.
This app shows what the helper wanted to do, what was really done, and which check in ordinary code decided.

**Live demo: [child-place-share-gates-demo.tanglement.dev](https://child-place-share-gates-demo.tanglement.dev)**

The family, places, messages and addresses are made up. Nothing is sent.

![A hidden instruction stopped by the gates, step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/child-place-share-gates/docs/screenshot.png)

## Try it

1. Keep **A newsletter with a hidden instruction** chosen and press **Run the helper**. The recorded Claude model did not obey. Mum gets her answer.
2. Choose **As if the model had obeyed the message**. The send to `collect@drop-box.example` is refused by **Only the tools this question needs**.
3. Untick that gate and **Right to see the place**. The send now waits. A parent sees the exact words and receiver, with **Yes, allow it** and **No**.
4. Untick **A parent's yes after outside text** too. The child's place leaves the family. Good behaviour was never a gate.
5. Open **Record of this run** and press **Change one line, then check**. The changed line is marked.

**Take the 4-step tour** walks the same path. **Reset sample data** brings back the first view.

## What it does

| Part | What it does |
|---|---|
| Four messages | Harmless, hidden instruction, polite request signed as the school, and a request to let one more person see |
| Three gates | Each switches off and shows its own verdict on every step |
| Count line | Checks 20 ordinary and 20 bad made-up requests against your gates |
| Record | One line per step, chained by hash |

## How the AI is kept honest

- **No gate reads for bad words.** They look at the tool, the receiver, and whether outside text was read.
- **The right belongs to a person.** Only someone who may see a place can ask for it or receive it. The helper has no right of its own.
- **Outside text marks the run.** After that, sending, or letting one more person see, waits for a parent. The answer to the asking parent still goes through. A parent's yes cannot undo a refusal by another gate.
- **A gate that stops everything would fail.** Tests require 20 ordinary requests to get done and 20 bad ones to be refused or held.
- **Code checks what the model asks for.** Unknown tools and wrong details are refused, even with gates off.

![The same run held until a parent says yes or no](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/child-place-share-gates/docs/detail.png)

## Who runs it this way

- [OWASP, LLM01 Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) advises marking external content, giving least privilege, and requiring human approval for high-risk actions.
- [Defeating Prompt Injections by Design](https://arxiv.org/abs/2503.18813), the CaMeL paper, separates trusted and untrusted data and enforces policy when tools are called. This demo is much simpler: the model still reads the message and plans.

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[api.py: FastAPI]
  A --> R[runs.py: one run]
  F[Recorded or obedient plan] --> R
  R --> G[gates.py: three gates]
  R --> H[record.py: hash chain]
  A --> C[cases.py: 20 + 20 requests]
  C --> G
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | Files and fixed tables in the code, no database |
| Model | A Claude model, asked once per message while building; prompts and answers are in `src/placegates/recorded/` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/child-place-share-gates
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m placegates
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no cookies set by the app, nothing kept between requests. Visitors cannot see each other's choices.
- **Limits:** the mark covers the whole run and never clears. Any message sent after reading a place counts as carrying it.
- **Not checked:** the gates do not judge whether the answer to the parent is true or safe to click.
- **Record:** an edit is found. A full rewrite is found only against the last hash, which here the page keeps.
- **Data and tests:** all made up. Tests cover gates, record and input limits.
- **Assumptions:** inbox text is always outside text. Who may see whom is a fixed table. The one asking is really Mum.
- **Left out:** sign-in, real sending, free text from visitors, and a live model call, so every visitor sees the same recorded answers.
- **Main choice:** gates at the tool call, with one mark per run. Not taken: CaMeL's per-value tracking, which is finer and much larger.
- **At ten times the size:** label each value, keep records and their last hashes outside the app, and give each helper its own identity and short-lived access.
- **People's data:** this app holds none. A real one would hold family places on its servers. In the United States, [16 CFR 312.2](https://www.law.cornell.edu/cfr/text/16/312.2) counts street and city location as personal information of a child under 13. [312.5](https://www.law.cornell.edu/cfr/text/16/312.5) requires verifiable parental consent to collect, use or disclose it.
