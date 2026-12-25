# Government AI go-live desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gov-ai-golive-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team building AI tools with a government department has to decide what to build, whether the
answers are safe to release, and whether the department can run the tool. This desk works
through three examples: pension questions, pest advice and clinic stock.

**Live demo: [gov-ai-golive-desk-demo.tanglement.dev](https://gov-ai-golive-desk-demo.tanglement.dev)**

Every country, person and document is invented.

![The problem and design screen for the pension tool](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gov-ai-golive-desk/docs/main.webp)

## Try it

1. Open **Release test** and press **Run release test**. It fails: the pension age question was answered from a replaced 2019 circular.
2. Tick **Use current documents only** and press **Run release test** again. It passes.
3. Open **Go-live and handover**. Tick **Monitoring on** and **Officer signs every decision**, and set **Government engineers trained** to 2. The decision changes to "Ready to go live". Press **Record decision**.
4. Open **Problem and design** and set **Data** to **May use a hosted service**. The model hosting choice and its reason change.
5. Open **Engineers across countries** and change the lead for clinic stock to "Lindi, Ombwe". The overbooking and distance warnings go, and a coaching note appears.

## Screens

| Screen | What it does |
|---|---|
| Problem and design | What the department said, the design it leads to, and a plan for the first two weeks |
| Release test | Runs the test questions and lets you ask your own |
| Go-live and handover | Handover settings, the checks behind the decision, and a record of decisions |
| Engineers across countries | Who leads each engagement, shared office hours and thin cover |

## How the AI is kept honest

By default no model is called: the answer is the retrieved passage itself. With `LLM_GATEWAY_URL` set, a model may write the sentence instead.

- **The release test runs the same answer code as your own questions.** Each test question goes through retrieval with the current settings. The limit: a pass covers the listed questions only, and "At what age can a non-resident get the old age pension?" still gets the resident rule.
- **Refusals are tested too.** A pass needs 90% right answers and each listed refusal. A question outside the guidance is refused only when its best match score is too low.
- **A model's sentence is compared with the passage.** Its digits must appear there and at least 60% of its main words. Otherwise the passage is shown. The limit: "is not payable from age 65" passes against "is payable from age 65".
- **Go-live needs more than a passing test.** It also needs monitoring, a named owner, a runbook, two trained government engineers and, where the output affects entitlement, an officer's signature. The limit: a person enters these settings, and no check verifies them.

![The release test failing on a replaced circular](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gov-ai-golive-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Design rules]
  A --> R[BM25 retrieval]
  R -.->|optional wording| G[Model gateway]
  R --> T[Release test]
  T --> L[Decision checks]
  A --> C[Team cover]
  A --> M[(Data in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Retrieval | BM25 written in the project, over short invented passages |
| Model | Optional gateway with a chat completions endpoint, called with httpx |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/gov-ai-golive-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m golive   # http://127.0.0.1:8080
```

## Technical details

- **Model call:** the request carries the question and the top passage, with the model name `default` unless `LLM_MODEL` is set. The app adds no API key, and each network step of the call has an 8 second timeout.
- **State:** held in memory, shared by all visitors and lost on restart. **Reset sample data** restores it.
- **Decisions:** recording one does not approve or deploy anything. The last 10 are kept per engagement.
- **Design:** the choices are fixed rules over four facts about the department. The page lets you change three of them.
- **Test language:** the design asks for a test set in each language, but the sample questions are in English.
- **API:** reference pages are at `/docs`.
- **Not included:** sign-in, a database, vector search and real government data.
