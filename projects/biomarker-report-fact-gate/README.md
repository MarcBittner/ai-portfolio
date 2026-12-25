# Biomarker Report Fact Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://biomarker-report-fact-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI can write a friendly summary of a blood test, but one invented number in it can frighten
someone or hide a problem. This app checks each written report against the lab results behind
it. A report that fails is blocked, and the reader gets a safe standard text instead.

**Live demo: [biomarker-report-fact-gate.demo.tanglement.ai](https://biomarker-report-fact-gate.demo.tanglement.ai)**

The five members and their results are invented. This is a demo, not medical advice.

![A blocked report with the wrong number marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biomarker-report-fact-gate/docs/main.webp)

## Try it

1. Press **Check the fluent writer on every member**. One of five reports passes. The page counts 4 invented numbers, 4 results left out, and 10 edge results stated without caution.
2. Press **Show a blocked report**. The words that failed are marked in the text, with the reason below.
3. Press **Try to promote the fluent writer**, then **Try the confident writer**. Both are blocked. Press **Promote the grounded writer**, and it is accepted.
4. In the text box, change a number and press **Check my edit**. The page names the number that is not in the results.
5. Press **Ask a live model to write it**. The page shows who answered and what the member would see. With no model connected, that is the standard text.

## What it does

The app is one page with four parts below the guide.

| Part | What it does |
|---|---|
| Report writers | Runs one of three prepared writers on the five members and counts the faults |
| Release gate | Allows or refuses a writer for production, with the reason |
| Check any text | Checks your own text, or a model's, against the chosen member's results |
| The checker is checked too | Plants known faults in clean reports and counts how many are found |

## How the AI is kept honest

- **A number that is not in the lab results blocks the report.** Where a sentence names one marker, the number must belong to that marker. Limit: it checks that a number exists, not its role. Swapping today's value with the previous one got through, and so did a number written in words.
- **Status, trend and diagnosis wording are checked by code.** "Within range" for a high result is blocked, and so is "You have prediabetes". Limit: this matches words, one marker at a time. "ApoB and LDL cholesterol are both within range" got through although both are high. So did "points to heart disease" and "Stop taking your medicine".
- **A model's report is shown only if the checks pass.** A test reply with a false value of 500 was blocked, and the standard text was shown. Limit: the page also shows the blocked text for comparison, as a demo. A real product would hide it.
- **A writer with one failed check is refused.** There is no average score to hide behind. Limit: the gate covers the five sample members, so passing says nothing about other results.
- **The checker is tested on planted faults.** It finds 21 of 21 and raises no alarm on the clean reports. Limit: the faults are the six kinds it was built to find. The texts above that got through are not among them.

![The release gate refusing the confident writer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biomarker-report-fact-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  P[Invented lab results] --> W[Three prepared writers]
  P -.->|optional| M[Model gateway]
  W --> C[Checker: numbers, status, trend, wording]
  M --> C
  P --> C
  C --> G[Release gate for writers]
  C -->|pass| R[Report shown]
  C -->|fail| T[Standard text shown]
  G --> A
  R --> A
  T --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with its own script, no framework |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Checker | Text patterns and comparisons in `checker.py` |
| Data | Python data in `data.py`; no database |
| Model | Optional; the server calls a chat gateway at `LLM_GATEWAY_URL` |
| Tests | pytest, and Ruff for linting |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/biomarker-report-fact-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
uvicorn biomarkerfacts.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in, and typed text is checked without being stored. When you ask a model, it gets the sample results. The visitor's network address goes along in a request header.
- **State:** the current production writer is one value in memory, shared by all visitors until **Reset production** or a restart.
- **Edge results:** a value within 6% of the range's width from a limit counts as borderline, and the report must say so.
- **Numbers:** allowed numbers are a marker's value, its previous value and its two limits. The number 1000 is also allowed.
- **Data:** five members with twelve markers each. The reference ranges are fixed in the code and are not clinical guidance.
- **Tests:** `tests/` covers the checker, the gate, the planted faults and the model path with a stand-in reply.
- **Not included:** real lab files, sign-in, review by a clinician, and storage of reports.
