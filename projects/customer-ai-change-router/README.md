# Where does a customer's custom request belong?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://customer-ai-change-router-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A bank buying an AI platform keeps asking for things of its own, and a careless yes splits
the product into one copy per customer. This app decides where each request belongs, lists
the checks to pass before switch-on, and writes a short brief for three audiences.

**Live demo: [customer-ai-change-router-demo.tanglement.ai](https://customer-ai-change-router-demo.tanglement.ai)**

The bank and its requests are invented.

![A request with its route, checks and three briefs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-ai-change-router/docs/main.webp)

## Try it

1. Press **Mask account numbers in process transcripts**. The route reads "Upstream to core", and two checks are marked "blocks".
2. Press **Send model calls to the bank's in-VPC endpoint**. The route is now a small hook in the shared product, with the bank's code kept in its own package.
3. Press **Swap in the bank's fine-tuned ranking model**. No code changes, but a model-risk sign-off still blocks switch-on.
4. In the form, tick **Needs a change inside the shared product** and press **Route it**. Your request goes to an extension point.
5. Change **Other customers who would want it (0-5)** to 4 and press **Route it** again. It now goes upstream.

## What it does

The main page has these parts.

- **Request list:** eight sample requests, each with a route chosen by the code.
- **Your own request:** a form with a title and five answers.
- **Route:** one of four: the shared product behind a flag, a small hook plus bank code, tenant settings, or a module for this customer alone.
- **Checks before switch-on:** what must be done first, and which items block.
- **Three briefs:** one for the bank's executives, one for the bank's engineers, one for the core product team.
- **Scorecard:** the router's answers on the eight samples next to their labels.

A working-day estimate comes with each route. It is a fixed planning formula, not a measurement.

## Why it is built this way

- **The route comes from short rules.** A core change wanted by at least 3 other customers goes upstream; other core changes get a hook. Without a core change it is settings if only the bank's values change, else a separate module. The answers to those questions are typed in, not worked out from the title.
- **Model and identifier changes add a blocking check.** A ticked model box adds a model-risk sign-off. A ticked identifier box adds a redaction test and a data-location review. The app lists these checks; it does not run them or stop a release.
- **The executive brief is checked for plain language.** No sentence may pass 22 words, and 15 listed technical terms count as a failure. It only matches that list, so other jargon passes.
- **The samples have expected routes.** The router matches 8 of 8, while sending everything to the shared product matches 2 of 8. The labels were written for these samples, so this is a check on the rules, not proof about real requests.

![The scorecard comparing the router with the expected routes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/customer-ai-change-router/docs/after.webp)

For your own request, the executive brief uses a fixed sentence, "We will make the change
you asked for."

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| A[FastAPI app]
  A --> E[Route, checks and briefs]
  D[Sample requests] --> E
  A --> V[Scorecard] --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file |
| Data | Sample requests written in the code; no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
python -m change_router.evaluate
uvicorn change_router.api:app --port 8080
```

## Technical details

- **No model:** the route, checks and briefs are plain Python.
- **Input limits:** a title of 3 to 120 characters and a customer count from 0 to 5. A title of two letters or a count of 9 gets HTTP 422.
- **A ticked core change wins:** the API then ignores "only the bank's own values change".
- **Privacy:** the app's code saves nothing you type.
- **Evaluation:** the evaluate command exits with 1 if a sample's route differs from its label or its executive brief fails the plain-language check.
- **Not included:** sign-in, stored requests, and any link to a ticket system or release process.
