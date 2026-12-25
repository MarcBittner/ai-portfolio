# Broker submission desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://broker-submission-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A commercial insurance broker gets a rambling email with an application form pasted below it.
This app turns that text into fields, compares sample quotes and
shows which carriers would take the risk.

**Live demo: [broker-submission-desk.demo.tanglement.ai](https://broker-submission-desk.demo.tanglement.ai)**

All businesses, people and carriers are invented.

![Extracted fields with a revenue conflict between email and form](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/broker-submission-desk/docs/main.webp)

## Try it

1. On the bakery sample, press **Extract fields**. The email says about 4.2 million in sales and the form says 3,850,000, so annual revenue is marked as a conflict.
2. Press **Send to the agency system**. It is blocked. Press one of the "use" buttons on the revenue row.
3. Press **Compare three quotes**. The cheapest one excludes a coverage the client needs. Press **Draft the client note**.
4. Press **Search appetite** for the prefilled roofing contractor. Each carrier gets a verdict and its guideline.
5. Press **Run the eval** to see results per field, including what the rules miss.

## What it does

| Part | What it does |
|---|---|
| Read a submission | Fields with status, value and evidence, and a box for your decision on unsettled ones |
| Compare quotes | Gaps against the requirement, a recommended carrier and a client note |
| Find a market | Checks four carrier guidelines for state, revenue and loss limits and match with the business |
| How good is it? | Scores the rules on labelled sample documents |

## How the AI is kept honest

- **A value only the model found is not accepted by itself.** It is held for review or as a conflict, or rejected if its claim fails the check. The limit: a single value from the text patterns that the model does not contradict is accepted without review, and patterns can be wrong.
- **A model claim needs support in the document.** Its quoted line must be in the text and pass a check against the value, or the patterns must have found the same value. The limit: the check is loose, so a wrong value can get through to review.
- **Gaps in quotes are computed in code.** In the client note, the model only does the wording. A draft is checked for dollar amounts, the recommended carrier and a "recommend" before another carrier, and replaced if it fails. The limit: these are a few text patterns, so a wrong note can pass.
- **It works without a model gateway.** Patterns read the fields and code writes the note. The limit: they miss phrasings such as "four and a half million", and a broken gateway reply can fail the request.

![Quotes compared, with the coverage gaps and the client note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/broker-submission-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Submission text] --> R[Text patterns]
  D -->|optional| M[Model gateway]
  M --> V[Quote and value check]
  M -->|optional wording| N
  R --> S[Field statuses]
  V --> S
  S -->|accepted| X
  S -->|review or conflict| P[Person decides]
  P --> X[Record shown on the page]
  Q[Sample quotes] --> G[Gap check] --> N[Client note]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Search | tf-idf over letter runs and cosine similarity, written in Python |
| Page | One static HTML file |
| Model | Optional, behind a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/broker-submission-desk
pip install -e ".[dev]"
pytest -q
python -m submission_desk.evaluate
uvicorn submission_desk.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before the last line to add the model.

## Technical details

- **Input:** plain text of up to 3000 characters. PDF and scanned forms are not read.
- **Required fields:** insured name, state, annual revenue and effective date.
- **Record:** nothing goes to an agency system. The server judges the field rows the page sends back, so a hand-made request can skip the block.
- **Appetite:** the matching is on letters, not meaning. A low match score declines a carrier.
- **Eval:** six short documents written for the demo, rules path only. It exits 1 below precision 1.0 or recall 0.85, and says nothing about accuracy on real submissions.
- **Model:** the request carries no key and no model name, so the gateway must supply both. A busy gateway is tried up to three times.
- **Privacy:** with a gateway set, reading with the model sends it the submission text and the visitor's address. Drafting the client note sends the address too.
- **State:** there is no database and no sign-in.
