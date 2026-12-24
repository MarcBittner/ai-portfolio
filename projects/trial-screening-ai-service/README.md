# Trial screening with a quote for every value

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://trial-screening-ai-service.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A clinic has a visit note in free text and must know whether the patient fits a study. This app pulls out the values, checks each against the note, applies the study rules, and asks a named person to confirm.

**Live demo: [trial-screening-ai-service.demo.tanglement.ai](https://trial-screening-ai-service.demo.tanglement.ai)**

All the data is invented.

![The screening page with a sample visit note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trial-screening-ai-service/docs/main.webp)

## Try it

1. Open the live demo. The first invented visit note is already in the box.
2. Press **Screen with AI extraction**. A table lists each value, the words of the note it was taken from, and whether the check accepted them. Below it, each rule shows pass, fail or review, then the decision.
3. Choose **HbA1c not in the note** and press **Screen with the pattern extractor only**. The missing lab shows review and the decision is needs-review.
4. Choose **Kidney function too low** and screen it. Type a **Reviewer name**, then press **Confirm enrol**. The server refuses, because the rules say ineligible.
5. Press **Hold for review**. The hold is recorded with its own hash and the hash of the entry before it, or "genesis" for the first.

## What it does

- **A visit note**: five sample notes, or your own text from 10 to 4000 characters.
- **What was extracted**: an AI model, or fixed text patterns, pull out age, eGFR (kidney function), ECOG (daily activity score), HbA1c (blood sugar) and blood thinner use.
- **The rules**: age 18 to 75, eGFR at least 60, ECOG 0 or 1, HbA1c 7.0 to 10.5, and no anticoagulant.
- **A person confirms**: enrol or hold under a typed name.
- **Offline eval**: the pattern extractor run over the five notes, with the expected decision beside the actual one.

## How the AI is kept honest

- **The model fills fields; code decides.** The rules compare the values with fixed limits, and the model returns no verdict that is used. Limit: a wrong value that passes the quote check is judged as if it were right.
- **A value needs a quote from the note.** A number is dropped unless its quote is in the note and contains that number. Limit: the check does not prove the number belongs to that field, so an age quoted as a kidney value would pass.
- **A missing value is not a pass.** A field with no accepted value shows review. A failed rule still makes the case ineligible. Limit: "none recorded" for blood thinners rests on a quoted phrase with the word "no" in it.
- **Enrolment is judged again on the server.** Confirm re-reads the note with the pattern extractor, refuses an empty name, and refuses to enrol unless the rules say eligible. Limit: the name is typed, not signed in.

![The result for a screened note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trial-screening-ai-service/docs/after.webp)

If the AI call returns an HTTP error, or the reply is plain text, the patterns take over and the page says so. A readable reply with none of the five fields also falls back to patterns, but the page still says AI model.

## Architecture

```mermaid
flowchart LR
  Page[Web page] --> Screen[Screen request]
  Screen --> AI[AI model through a gateway]
  Screen --> Patterns[Pattern extractor]
  AI --> Check[Quote check]
  Patterns --> Check
  Check --> Rules[Typed rules]
  Page --> Confirm[Confirm request]
  Confirm --> Patterns
  Confirm --> Audit[Hash-chained list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web server | FastAPI with Uvicorn |
| Input shapes | Pydantic |
| Page | One HTML file with its own script |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Storage | Memory only |

## Run it

You need Python 3.11 or later. Without a gateway address the AI button uses the patterns and says so.

```bash
pip install -e '.[dev]'
python -m tsas.evaluate
uvicorn tsas.api:app --port 8080
```

## Technical details

**Privacy.** With a gateway set, the AI button sends the text in the box to it. Use invented notes only.

**Limits.** The pattern extractor knows a few phrasings. It reads any listed drug name as current use, even in "stopped warfarin". It cuts longer numbers short, so HbA1c 10.59 is read as 10.5. A blood thinner outside its list, next to the words "No anticoagulants", is read as none. Entries in the audit list are chained with SHA-256, shortened to 16 characters. The list keeps the latest 200 and empties on restart.

**Data.** The five notes and their expected answers are written in `domain.py`.

**Tests.** Run `pytest -q`. One test fails today: it expects all five fields from the note that tries to override the rules, and that note states no blood thinner answer. The decision check in `python -m tsas.evaluate` passes.

**Not included.** No database, no sign-in, no real patient records.
