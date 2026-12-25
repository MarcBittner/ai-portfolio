# Biomarker Report Fact Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://biomarker-report-fact-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI can write a friendly summary of a blood test, but a made-up number in it can frighten
someone or hide a problem. This app checks a written report against the lab results behind it.
When a live model's report fails a check, the member's view shows a standard text instead.

**Live demo: [biomarker-report-fact-gate.demo.tanglement.ai](https://biomarker-report-fact-gate.demo.tanglement.ai)**

The members and their results are invented. This is a demo, not medical advice.

![A blocked report with the wrong number marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biomarker-report-fact-gate/docs/main.webp)

## Try it

Steps 1 to 3 use prepared writers, not AI.

1. Press **Check the fluent writer on every member**. One of five reports passes. The page counts 4 ungrounded numbers, 4 omitted flags and 10 cases of missing uncertainty.
2. Press **Show a blocked report**. Member 1's report appears with the wrong number marked and the findings listed below.
3. Press **Try to promote the fluent writer**, then **Try the confident writer**. Both are blocked. Press **Promote the grounded writer**, and it is promoted.
4. In the text box, change 104 to 127 and press **Check my edit**. The findings say that 127 is not in the results.
5. Press **Ask a live model to write it**. When a reply or a fallback comes back, the page shows who answered and what the member would see.

## What it does

The app is one page with a guide and these parts.

| Part | What it does |
|---|---|
| Member panel | Shows the chosen member's results |
| Report writers | Runs a chosen writer on the five members and counts the faults |
| Release gate | Allows or refuses the chosen writer, with the reason |
| Check any text | Checks the text in the box, or a live model's report, against the chosen member |
| The checker is checked too | Shows how many planted faults the checker catches |

## How the AI is kept honest

- **Some status, trend and diagnosis wording is flagged.** "Your ApoB is within range" is flagged for Member 1, whose ApoB is high, and so is "You have prediabetes". Limit: this matches word lists. "ApoB and LDL cholesterol are both within range" raises no status finding, and "Stop taking your medicine" is not caught.
- **The member view takes the model's text only when no check fires.** When a check fires or no gateway is set, it takes the standard text. Limit: some malformed replies fail the request. The demo also shows blocked model text, unless it is empty, for comparison. Passing does not make a text right: for Member 5, with nothing out of range, an empty reply passes.
- **The checker is tested on planted faults.** It catches 21 of 21 and raises no alarm on the clean reports. Limit: the faults are six known kinds, made to fit the grounded writer's wording.

![The release gate refusing the confident writer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/biomarker-report-fact-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> W[Prepared writers]
  A -.->|optional| M[Model gateway]
  A -->|typed text| C[Checker]
  W --> C
  M --> C
  P[Invented lab results] --> C
  C --> G[Gate for prepared writers]
  C -->|model text, no findings| R[Model text in member view]
  C -->|model text, findings| T[Standard text in member view]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with its own script |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Checker | Text patterns and comparisons in `checker.py` |
| Data | Python data in `data.py` |
| Model | Optional chat gateway at `LLM_GATEWAY_URL` |
| Tests | pytest, and Ruff for linting |

## Run it

Needs Python 3.11 or newer. For a live model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions`. The app sends it no API key and no model name.

```bash
cd projects/biomarker-report-fact-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
uvicorn biomarkerfacts.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in, and the app does not save the text you check. A live model request sends the chosen member's invented results, and passes a visitor address, read from the incoming request, in a request header.
- **Promotion:** the production writer is a label held in memory. It does not change which text the member view shows.
- **Edge results:** a value inside its range counts as borderline when it is within 6% of the range's width from the upper limit, or from a lower limit above zero. In a clause naming that one marker, calling it "within range" with no hedge word is flagged.
- **Data:** five members with twelve markers each. The reference ranges are fixed in the code and are not clinical guidance.
