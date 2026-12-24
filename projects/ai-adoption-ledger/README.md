# One table that says which AI workflows to scale, fix or stop

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-adoption-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Leaders see many AI tools and cannot tell which ones work, what they cost or whether anyone
uses them. This app puts test results, weekly cost and use in one table and applies written
rules to each row.

**Live demo: [ai-adoption-ledger.demo.tanglement.ai](https://ai-adoption-ledger.demo.tanglement.ai)**

The company, a car insurer, and all its figures are invented.

![The table of workflows with cost, use and decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-adoption-ledger/docs/main.webp)

## Try it

1. Read the selected row, Damage photo notes. It is stopped because a safety check did not pass in full.
2. Press **Try the fix** below it. The decision changes to Scale, using recorded results for the change.
3. Press **Run the six cases**. The table marks the reports and says what answered each.
4. Press **Write the update**. Code writes the figures, and a model may add a suggested first step.
5. Click the Meeting action items row to see why it is marked for retiring.

## What it does

| Part | What it does |
|---|---|
| The ledger | Test pass rate, weekly cost, users, hours saved and a decision for each workflow |
| Run an eval live | Sends six reports to a model and marks the queue it picks |
| What to build once | Capabilities that two or more workflows build on their own |
| Update for leaders | A summary from the rules and backlog, with an optional model suggestion |

## How the AI is kept honest

- **Rules make the decisions.** The first match wins: stop, fix quality, retire, fix adoption, then scale. Limit: the test results, use and costs are fixed sample data.
- **A safety check is all or nothing.** One failed case in a safety group stops the workflow, whatever its average. Limit: a group counts as safety only when it is labelled so.
- **The live test is marked by code.** A reply is searched for the four queue words, and passes when the one word found is right. Limit: "not injury" passes an injury report, and six cases are only a smoke test.
- **A suggestion with a digit is dropped.** A reply holding an ordinary digit, `$` or `%` is not shown. Limit: numbers written as words get through, and the wording is not otherwise checked.

![The update for leaders after trying a fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-adoption-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Sample workflow data] --> R[Decision rules]
  R --> T[Table]
  D --> B[Backlog]
  R --> U[Update for leaders]
  C[Six reports] --> M[Model or keyword rule]
  M --> K[Code marks the answer]
  U -.->|names and decisions| M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic |
| Model | Optional, behind `LLM_GATEWAY_URL`, with a keyword rule without one |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The app is at http://127.0.0.1:8080.

```bash
cd projects/ai-adoption-ledger
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn ledger.api:app --port 8080
```

## Technical details

- **Rules:** stop when a safety group has a failure; fix quality when another group is under 90 percent; retire when under 40 percent of eligible people use it and the time saved, at 45 dollars an hour, is under ten times the cost; fix adoption when use is under 40 percent; otherwise scale.
- **Model calls:** one for each of the six reports, and one for the suggestion. The suggestion prompt holds a fixed instruction, the workflow names and their decisions. Model calls also pass a visitor address to the gateway.
- **Without a model:** a keyword rule routes the reports and is labelled as such, and no suggestion is written.
- **Backlog:** capabilities are ordered by the number of separate copies.
- **State:** nothing is stored. A tried fix lasts until **Undo the fix** or a reload.
- **Not included:** real usage data, running the tests of the workflows and sign-in.
