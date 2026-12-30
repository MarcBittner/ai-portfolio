# Advisor draft desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://advisor-draft-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A travel host agency lets AI draft each advisor's website. A draft can claim a credential the advisor does not hold, quote a price that has ended or invent a client review. This desk checks every draft against the advisor's record and publishes only what a person has approved.

All advisors, trips, prices and reviews are made up.

## Try it

1. Open the demo and press **Guided tour**, or load a draft yourself.
2. Press **Publish page** to see why it is refused.
3. Repair the findings, or keep a warning with a written reason, then publish with your name.
4. Open **Writer scorecard** to see which of two writer prompts would be released.

## What it does

- Twelve checks run in code: empty sections, credentials, expertise, prices, expired offers, promises, reviews, client names, unfinished text, the seller of travel number, price wording and photo descriptions.
- Each finding quotes the sentence, says why and offers a repair.
- Publishing is refused while a blocking finding is open, a warning has no reason, or the text changed after it was checked.
- The scorecard runs the same checks over each writer prompt's drafts and holds a prompt above the blocked share you set.

## How the AI is kept honest

- The model only writes. Code decides what may be published, and a person approves.
- "Draft with a live model" sends the advisor's record without client names. If no model answers in a usable form, a scripted draft is shown and labelled.
- The checks are word and number patterns. A claim worded in an unusual way passes them, so the person approving still has to read the page.
- The scorecard uses scripted drafts, three for each prompt. It shows how a release gate works, not how a particular model behaves.
- Nothing is stored. An approval is returned to the browser and not kept.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[Writer: live model or scripted draft]
  A --> C[Checks against the advisor record]
  C --> P[Publish gate: approver and checked text]
  C --> S[Writer scorecard]
```

## Run it

```bash
pip install -e ".[dev]"
pytest -q
python -m draftdesk   # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-style gateway to use a live model.
