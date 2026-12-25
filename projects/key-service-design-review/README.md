# Design review for a key signing service

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A service that signs transactions with private keys must be designed with care, and a written
proposal can promise more than the design delivers. This app checks a proposal's design facts
against a fixed checklist, gives a verdict and lists who has to sign off.

There is no live demo; run it on your own machine. The proposals are invented.

![A proposal put on hold, with the claims its design contradicts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/key-service-design-review/docs/main.webp)

## Try it

Start the app with the commands under Run it, then:

1. Press **1. A sound RFC with two process gaps**. The verdict is SHIP WITH CONDITIONS, 94 out of 100.
2. Press **2. The RFC whose prose promises more than its design**. It is put on HOLD at 47, and six written claims are contradicted by the design.
3. Press **3. Backup rework that was never restored**. It is put on HOLD at 81.
4. Press **4. Show the eval**. It reports precision and recall on seeded defects.

## What it does

| Part | What it does |
|---|---|
| RFC list | Holds three invented proposals, each with prose claims and structured design facts |
| Review | Shows verdict, score, failed checks, contradicted claims, sign-offs and questions for the author |
| Eval | Seeds defects into a sound design and scores how the checklist finds them |

The checklist has 18 checks, including key storage, approvals, policy, backup, rotation, audit,
logs, rollout, supply chain, testing and incidents.

## How the AI is kept honest

A model is optional and only words a short review note.

- **Code decides the verdict.** A failed critical check, or three failed high checks, means HOLD. Other failures mean SHIP WITH CONDITIONS. The limit: the checks trust the stated design facts and do not inspect any code.
- **Contradictions are found by matching words.** A claim is listed when it contains a keyword of a failed check. The limit: the match does not read meaning, so a sentence that denies a feature can be listed too.
- **A model note gets a light check before it is shown.** Its opening word and the digits of the score are compared with the result. The limit: the rest of the note is not checked.

![The findings and sign-offs for a proposal on hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/key-service-design-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Proposal design facts] --> C[18 checks]
  C --> V[Verdict and score]
  C --> S[Sign-offs and questions]
  N[Proposal prose] --> X[Contradicted claims]
  C --> X
  V --> M[Optional model note]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| Model | Optional, through a shared gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and a seeded evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/key-service-design-review
pip install -e ".[dev]"
pytest
PYTHONPATH=src python -m key_review.evaluate
PYTHONPATH=src uvicorn key_review.api:app --port 8080
```

Open http://localhost:8080 in a browser. Without `LLM_GATEWAY_URL` the note comes from the template.

## Technical details

- **Score:** critical checks weigh 10, high 6 and medium 3. The score is the share of weight that passed, out of 100.
- **Eval:** the seeded cases are labelled with the defects put into them and the three proposals are labelled by hand. Cases and checks share an author.
- **Model data:** with the box ticked, the verdict, score, first finding and the visitor's network address go to the model gateway.
- **Input:** the app reviews its built-in proposals. It takes no proposal of your own.

- **Not included:** sign-in, saving reviews, and any real key material.