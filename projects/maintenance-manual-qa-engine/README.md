# Answers from a repair manual, with the page they came from

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://maintenance-manual-qa-engine.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A technician with a broken machine needs the exact step, number and safety warning from
the manual, not a guess. This app answers a question with the passage and its page, and
can decline when the manuals do not cover it.

**Live demo: [maintenance-manual-qa-engine.demo.tanglement.ai](https://maintenance-manual-qa-engine.demo.tanglement.ai)**

The machines, manuals and part numbers are invented.

![The filter question answered with its warning and source](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maintenance-manual-qa-engine/docs/main.webp)

## Try it

1. Press **How do I replace the return-line filter?** The procedure comes back as written, with its safety warning and the page it is on.
2. Press **Fault E-504: what do I check?** The fault row is looked up, and the section it points to is returned with it.
3. Press **What is the warranty period?** No answer is given, and the closest passages are listed.
4. In **Chunking** pick fixed windows and ask the filter question again. The warning is gone and the answer comes from the wrong page.
5. Open the **Eval** tab and press **Run eval** to compare four setups.

## Screens

| Tab | What it does |
|---|---|
| Ask | A question, the answer, its warnings and sources, and a trace of the lookup and search |
| How it reads the manuals | The same manuals cut two ways, side by side |
| Eval | Four setups scored on 28 questions, with a pass or fail gate |

## How the AI is kept honest

A model is used only when the box **phrase the answer with the model** is ticked.

- **A model reply is checked before it is shown.** A reply with no citation, or with a run of digits found in no retrieved passage, is replaced by the passage. The limit: a right number tied to the wrong part or a wrong statement in words gets through.
- **Warnings are attached by code.** The warning lines of the passages used as the answer are shown with it. The limit: a model reply can cite another passage whose warning is not shown, and fixed windows have no warning box.
- **A procedure stays in one piece.** The layout-aware reader makes one passage per section and one per table row, with its caption. The limit: the manuals are already split into sections and rows in the code, and no PDF is read.
- **It can decline to answer.** With no table lookup, it declines when 60% or less of the question's main words are found in the top three passages, their titles and manual names. The limit: this counts words, so a question the manuals do not cover can still be answered.

![The same question with fixed windows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maintenance-manual-qa-engine/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  A --> G[Agent]
  G --> L[Fault and torque lookup]
  G --> S[Keyword and vector search]
  L --> C[Passages from the manuals]
  S --> C
  G -.->|optional, checked| M[Model gateway]
```

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Search | BM25 and hashed embeddings, written in Python |
| Page | One HTML file with its own script |

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
python -m mmqa.evals              # exits 1 below the gate
uvicorn mmqa.api:app --port 8080  # http://127.0.0.1:8080
```

For the model box, set `LLM_GATEWAY_URL` to a chat gateway that takes requests with no model name or key.

## Technical details

- **Search:** by default, keyword scores and hashed word and letter-group vectors are merged by rank, then exact part numbers, fault codes and title words are boosted.
- **Lookups:** with layout-aware chunking, a question such as "fault E-417" reads that row of the fault table, and "torque for RV-77" reads that row of the torque table.
- **Gate:** the layout-aware, hybrid and rerank setup must reach 0.9 for hit@3, 0.8 for mean reciprocal rank and 0.85 for answers, decline the four uncovered questions and decline no covered one.
- **What the scores mean:** The questions and manuals were written together, so the numbers compare setups and do not predict real accuracy.
- **Privacy:** there is no sign-in. With the model box ticked and an answer found, the question, the source passages and the visitor's address are sent to the gateway.
- **Tests:** `pytest -q` covers the two readers, lookups, refusal, the reply check, the main routes and the gate.
- **Not included:** reading PDF or scanned manuals, or real equipment data.
