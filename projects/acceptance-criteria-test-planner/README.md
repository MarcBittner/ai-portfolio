# A test planner for a software release

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://acceptance-criteria-test-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A tester rarely has time to test a whole release. This app ranks what to test first, fits the
work into the hours available, says what stays untested and lists the questions to ask about
unclear requirements.

**Live demo: [acceptance-criteria-test-planner.demo.tanglement.ai](https://acceptance-criteria-test-planner.demo.tanglement.ai)**

All sample releases are invented.

![A ranked test plan with tradeoffs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/acceptance-criteria-test-planner/docs/main.webp)

## Try it

1. Press **1. Billing retry and dunning release**. Six stories are ranked; with 8 hours, four are covered and S3 and S6 are deferred.
2. Change **Test hours** to 4 and press **Plan the release**. Only two are covered. The admin refund tool, ranked second, no longer fits, and a smaller lower story takes the leftover time.
3. Read the Admin refund tool card. The criterion that asks for "fast" and "easy" is marked vague, and the gaps come with questions for Product and Engineering.
4. Press **Draft clarification note**. A model may add questions and write a short summary. This can be slow.
5. Open **Eval** to see the checks on five hand-labelled scopes.

## Screens

| Screen | What it does |
|---|---|
| Plan a release | Sample or pasted scope, hours, ranked stories, tradeoffs, coverage gaps, test cases and questions |
| Eval | How the rules score on the labelled scopes |

## How the AI is kept honest

- **The plan is made by rules alone.** Each story scores four times its impact and risk points plus twice its scope points. The model sets no score, hours or gap.
- **Deferred work is named.** Each deferred story lists the hours it needed, the hours left and its open gaps.
- **A model question is checked against its quote.** The quote text must appear in the scope, the owner must be Product or Engineering, and digits in the question must appear in the quote. The match does not show that the question is relevant.
- **A model summary may not add numbers.** Its digit groups must all appear in the computed facts. A right number in the wrong place, or one written as a word, passes.

![A rejected model question](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/acceptance-criteria-test-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[Parser]
  P --> C[Criteria checks]
  C --> R[Ranking and hours]
  A --> M[Model gateway]
  A --> V[Eval on labelled scopes] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Rules | Python `re` patterns and arithmetic |
| Page | One static HTML file |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/acceptance-criteria-test-planner
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn actp.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Points:** impact and risk are 5, 3 or 1; scope is 3 for new, 2 for change and 1 for a fix.
- **Hours:** one hour, plus half an hour per extra criterion and half for high risk. Then half for a vague or missing story, or else a quarter for gaps.
- **Filling the budget:** stories are taken in rank order; one that does not fit is skipped and the next is tried.
- **Vague:** a criterion is vague when its first 300 characters hold a listed word such as fast or easy. One without them counts as measurable, even if it cannot be tested.
- **Limits of the rules:** they match keywords and do not understand negation. Hours are estimates. No tests are run and no test tool is connected.
- **Input:** up to 8,000 characters and 30 stories. Extra criteria past 20 in a story are dropped.
- **Privacy:** in model mode the scope is sent to the gateway. The web app writes no file.
- **Eval:** the labels are the author's, so it checks known phrasings and not real release scopes.
