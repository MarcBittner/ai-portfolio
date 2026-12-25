# Therapy benefits check desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://therapy-benefits-check-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a therapy practice sees a new patient, someone must find out what the insurance plan
covers. This app reads the card, the insurer's page and the intake note, and can hand a
check to a person with questions to ask.

**Live demo: [therapy-benefits-check-desk.demo.tanglement.ai](https://therapy-benefits-check-desk.demo.tanglement.ai)**

All patients and plans are invented, and filing is simulated.

![A copay shown as unknown because the card and the insurer page disagree](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapy-benefits-check-desk/docs/main.webp)

## Try it

1. The page opens on **The card is out of date**. Press **Check benefits**. The card says 20 and the insurer page says 40, so the copay is unknown.
2. Type 40 into **answer from call**, press **Confirm**, then **File to patient record (simulated)**.
3. Pick **Authorization required** and press **Check benefits**. A packet shows that the progress note is missing.
4. Pick **Terminated, but there is a second plan** and check it. It names the second plan to verify.
5. Pick **Everything agrees** and press **Check, with a model second read**.

## What it does

| Part | What it does |
|---|---|
| Cases | Offers made-up cases with different problems |
| Documents (edit any of them and run again) | Holds the card text, the insurer page and the intake note |
| Questions for the call | Lists what to ask the insurer or family |
| Prior authorization packet | Matches required document names against the intake note's attached line |
| Filed records (simulated) | Lists recent filed checks and which fields a person confirmed |

## How the AI is kept honest

- **Fields under 85 percent block filing.** The server refuses to file while one is open. Limit: the typed answer is not validated.
- **Confidence starts from the documents.** Fixed rules score whether sources agree, hedge or are unreadable. Limit: the scores are set by hand, not measured.
- **Some doubts leave a field open.** Words such as "may" or "call to confirm", or two readable values that differ, can do this. Limit: "Not required unless over 6 visits" reads as not required.
- **The model is a second reader.** It can lower a field's score, but it fills in no value. Limit: the quote it gives need not support its answer.
- **The reader is scored against a naive one.** A release gate fails if the live reader files a check that needed a person. Limit: a few hand-written cases, which do not measure accuracy on real documents.

![The eval table, comparing the first-match reader with the evidence-scored reader](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapy-benefits-check-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Field readers and scores]
  E --> D[File or hand to a person]
  A --> M[Quote check]
  M --> G[Chat-completions gateway]
  M --> E
  A --> S[Runs and filed list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| Readers | Python standard library |
| Model | Optional, through a gateway |
| Data | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/therapy-benefits-check-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m benefits.evaluate
uvicorn benefits.api:app --port 8080
```

Open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` first. The request carries no API key and no model name, so the gateway must supply them.

## Technical details

- **Privacy:** the filed list is shared by all visitors, and run ids are simple counters, so one visitor can act on another's run. Type no real data.
- **Model calls:** the second read sends the documents and a visitor address to the gateway.
- **Second plans:** found only as a capitalised name ending in "Health" after "covered under", "secondary plan" or "secondary insurance". Others are missed, and the check can then be filed.
- **Data:** the card photo is represented by its text. There is no OCR and no real insurer site.
- **Limits:** state is in memory. An oddly shaped gateway reply can cause a server error.
