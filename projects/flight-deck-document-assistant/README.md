# Flight deck document assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://flight-deck-document-assistant-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A pilot needs one answer out of a thick handbook, and needs it exact. This app takes a question
and by default returns the passage from the manuals with its document and page number. It can also decline to
give an answer.

**Live demo: [flight-deck-document-assistant-demo.tanglement.dev](https://flight-deck-document-assistant-demo.tanglement.dev)**

The aircraft, a "KT-70" turboprop, and its documents are invented. **Not for flight use.**

![A checklist with its caution and cited sources](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-deck-document-assistant/docs/main.webp)

## Try it

1. On **Ask**, press **What do I do if hydraulic pressure is low?** The checklist comes back as written, with its caution and the cited page and section.
2. Press **What does alert ENG-47 mean and what should I do?** Under **What the system did** you see a lookup in the crew alert table, then the checklist the alert points to.
3. Press **What is the passenger baggage allowance?** It gives no answer, and lists the closest passages for a person to check.
4. Open **Eval gate** and press **Run eval**. You see a pass or fail line and four retrieval setups side by side.
5. Open **Token budget**, press **Reset the day**, then **Replay 5 crew questions** until the badge reads "stopped". Back on **Ask**, tick **phrase the answer with the model** and press the hydraulic question again. The passage still comes back and the page says the model was not called. **Reset the day** clears it.

## What it does

| Part | What it does |
|---|---|
| Ask | Answers from a handbook, a flight manual, an equipment list and an operations bulletin |
| How it reads the documents | Shows the same text cut by layout and cut into fixed windows |
| Eval gate | Scores retrieval setups against hand-written questions |
| Token budget | Tracks estimated model spend for the day, can warn, and blocks calls that do not fit |

## How the AI is kept honest

- **The answer is the document's own text by default.** The model is a box you tick. Its reply is dropped if it has no citation, cites a source outside those sent, or has a run of digits not found in them. The limit: "turn the standby pump off [S1]" passes, and so can numbers in words, signs, fractions, commas and a citation written "[S5, S2]".
- **It can decline to answer.** With no lookup hit, it refuses when too few of the question's content words are found. The limit: it matches words, so a crosswind limit "on the moon" still gets the wind table, and under layout cutting a known alert code skips the rule.
- **Layout-aware cutting keeps a procedure whole.** A checklist or text section is one chunk, its warnings and cautions pulled out, and a table row is its own chunk. The limit: it relies on the documents having that structure, and the fixed-window choice does not do it.
- **A spent budget blocks the model call and keeps the passage.** Before a call, the input plus the largest reply must fit. The limit: token counts are estimates, and a smaller call may still fit after the badge reads "stopped".

![The eval gate comparing four retrieval setups](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/flight-deck-document-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  D[Four invented documents] --> C[Layout or fixed-window chunks]
  C --> S[BM25, hashed features, rerank]
  A --> S --> G[Refusal rule]
  G --> E[Cited passage]
  G -->|if ticked and within budget| M[Model gateway] --> V[Citation and number check] --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic, one static page |
| Retrieval | BM25 and hashed word, word pair and trigram features, fused by rank and reranked |
| Model | Optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest, plus the eval gate as a command |

## Run it

You need Python 3.11 or later. Run these from the repository root.

```bash
cd projects/flight-deck-document-assistant
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m flightdocs.evals
uvicorn flightdocs.api:app
```

The eval command exits 1 below the gate. Open the address uvicorn prints.

## Technical details

**Lookups.** A question that names an alert or equipment code, with no separator, one hyphen or one space inside it, pulls its table row, and for an alert the linked checklist. This works with layout cutting only.

**Budget.** Counted per UTC day, which rolls over at the next call or replay, 6000 tokens by default (`TOKEN_BUDGET`). Cost is shown at a reference price of $3 and $15 per million input and output tokens. The replay button charges estimates without calling a model.

**Eval.** 28 hand-written questions, 4 of them unanswerable. The set is small and was written with the documents. The scores compare setups. They do not estimate accuracy on real manuals.

**Privacy.** When the model is called, your question and the source passages go to the gateway, with the forwarded-for or connection address as `x-visitor-id`.

**Limits.** One budget in memory, shared by all visitors and reset on restart. A model reply with null content gives a server error. No streaming, no accounts, no real aviation data.
