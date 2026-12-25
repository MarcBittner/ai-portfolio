# Client brief to build plan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-brief-to-build-plan-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Client work often starts with a loose paragraph. This app turns it into a numbered list of
requirements and the questions to ask before quoting a price. It can also review existing
Python code. It uses fixed rules, with no model.

**Live demo: [client-brief-to-build-plan-demo.tanglement.dev](https://client-brief-to-build-plan-demo.tanglement.dev)**

The sample brief and sample code are invented.

![A sample brief turned into an estimate, questions and requirements](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-brief-to-build-plan/docs/main.webp)

## Try it

1. A sample brief from a plumbing company is loaded. Press **Build plan**. The estimate reads 13 to 28.4 developer days, with 7 open questions.
2. Read **Questions to ask the client**, then the **API sketch** and the **Acceptance tests**.
3. Press **2 · Existing code review**, then **Review code**. The summary reads 2 high, 5 medium and 3 low, and each finding has a line number.
4. Change the brief or the code and run it again.

## Screens

| Screen | What it does |
|---|---|
| Client brief | Shows a day range, questions, requirements, an API sketch and test outlines |
| Existing code review | Lists defects in a pasted Python file by line, with a severity and advice, then design advice |

## Why it is built this way

- **The plan comes from fixed rules, so the same text gives the same plan.** You can read each rule in `brief.py`. The limit: the rules match words. Each piece of text gives at most one action, so "book a visit and cancel it" gives no cancel endpoint.
- **A functional requirement gets a test that someone without the role is refused.** It sits beside a test of the normal case. The limit: these are sentences to build from, and nothing runs them.
- **Once a requirement counts toward the estimate, more open questions raise its high end.** The limit: the days per requirement are fixed guesses in the code, and the only way to answer a question is to edit the brief.
- **The code review reads the syntax tree and does not run your code.** It reports patterns such as SQL built with an f-string or `requests.post` with no timeout. The limit: it misses SQL built on an earlier line or with `format`, and a key assigned with a type hint. Inside a function, a `get` call in a `for` or `while` loop on a name containing "cur" is flagged as a database call.

![Findings for the sample code, each with a line and a severity](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-brief-to-build-plan/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[brief.py]
  A --> R[review.py]
  R --> S[Python ast module]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web | FastAPI, Pydantic and Uvicorn, with one static HTML page |
| Rules | `re` patterns for the brief, the `ast` module for code |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. From the repository root:

```bash
cd projects/client-brief-to-build-plan
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn brief_plan.api:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Endpoints:** `POST /api/plan` takes `brief`, `POST /api/review` takes `code`, `GET /api/samples` returns the samples and `GET /health` answers ok.
- **Size:** a brief must be 20 to 8,000 characters and code 5 to 20,000. Outside that the request is refused.
- **Requirements:** a pattern in `brief.py` cuts the brief into pieces, for example at a line break. Pieces of 8 characters or fewer are dropped.
- **Questions:** vague words such as "fast" or "etc" in a kept piece raise a question, at most once per word. Missing role words and missing date words add one each. These checks match words, so they can be wrong.
- **Estimate:** 1.5 days for each feature and 2 for each quality target give the low end.
- **Secrets:** the review looks for a long text value assigned to a plain variable whose name contains `password`, `secret`, `api_key` or `token`.
- **Privacy:** there is no sign-in and no database. The code does not store what you paste.
- **Not included:** no model call, no other languages in the review and no saved plans.
