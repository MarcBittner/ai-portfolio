# LLM Call Inventory

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-call-inventory.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health research company may not know which of its services call an AI model, which model, and
whether patient data goes with it. This app reads the code of five sample services, lists the model
calls it finds and says which rules they break.

**Live demo: [llm-call-inventory.demo.tanglement.ai](https://llm-call-inventory.demo.tanglement.ai)**

The services, contract terms and patient text are invented.

![The inventory with one model call opened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-call-inventory/docs/main.webp)

## Try it

The approved list and the log are shared by visitors, so press **Reset** and reload the page first.

1. Press **Scan services**. You see 5 model calls found, 4 need work.
2. Press the visit_summary.py row. It lists a moving model alias, a model that is not approved and a way around the gateway, above the code.
3. Press **Send through gateway**. It says the call is refused and nothing is sent.
4. Under **Add a model**, press **Add to approved list**. It is not added, because gpt-4o is not a pinned version. Change the **Model** there to gpt-4o-2024-08-06 and press it again.
5. In the gateway box, change **Model** to gpt-4o-2024-08-06 and press **Send through gateway**. It is allowed, with 3 identifiers removed, and shows the text that would be sent.

## What it does

| Part | What it does |
|---|---|
| Inventory | Lists each call found with its file and line, provider, model, data class and features |
| Gateway | Checks a provider, model and data class against the approved list, strips some identifiers when the data class is PHI, and logs the decision |
| Approved list | Shows the allowed models with retention, contract flag and features, and takes new ones |
| Try your own code | Scans Python you paste |

The contract flag is a BAA, a signed agreement to handle health data.

## Why it is built this way

- **The code is parsed, not run.** Python's syntax tree is read, so a scan does not need the service's secrets or packages. The limit: it matches known call names, and other ways of calling a model are missed.
- **One rule function serves both checks.** The inventory and the gateway call it. The limit: the gateway screen sends no list of features, so it does not check them there, and it does not check whether a service holds its own provider access.
- **A model the scan marks unknown is refused.** A list cannot approve a model nobody can name. The limit: the scan reads names loosely. A name set more than once can be judged by an earlier constant, and a default passed by position to os.getenv is taken as the model.
- **Log records are chained.** Each record after the first carries the hash of the one before, so an edit that leaves the hashes alone breaks the check. The limit: the hash has no secret key, removing records from the end is not noticed, and the log starts again after 200.

![A call allowed by the gateway with identifiers removed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-call-inventory/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[One web page] --> API[FastAPI app]
  S[Sample services] --> SC[Scanner]
  API --> SC
  API --> R[Approval rules]
  API --> G[Gateway]
  G --> R
  G --> L[Chained log]
  R --> A[Approved list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web server | FastAPI with Uvicorn |
| Scanner | The standard ast module |
| Page | One HTML file with its own script |
| Storage | No database |
| Tests | pytest and ruff |

## Run it

You need Python 3.11 or newer. Run these in the project folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn call_inventory.app:app --port 8080
```

## Technical details

- **Calls read.** Anthropic, OpenAI-style and AWS Bedrock call shapes. The model comes from text in the call, a plain module constant, or the second argument of an os.getenv or os.environ.get call. One client address can name the provider for a whole file.
- **Data class.** A guess from words in parameter and variable names, such as patient or transcript. It can be wrong or come out unclassified.
- **Pinned version.** A model id counts as pinned when it holds eight digits in a row, a date written like 2024-08-06 or a version such as -v2:0.
- **Privacy.** No provider is called. When the data class is PHI, the gateway strips some written forms of email addresses, phone numbers, US social security numbers, MRN record numbers and DOB birth dates. Other forms and names stay.
- **State.** The list and the log live in memory. A restart puts back three starting models and an empty log.
- **Tests.** Run `pytest` for the scan results, approval rules, refusal, redaction and the log chain.
- **Not included.** Sign-in, a real provider call, scanning a whole repository and languages other than Python.
