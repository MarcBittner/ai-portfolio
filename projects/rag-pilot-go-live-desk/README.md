# RAG Pilot Go-Live Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rag-pilot-go-live-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A document assistant works in the demo and then gives wrong answers in the customer's own test. The engineer
on site has a few days to fix it. This desk shows where each answer is lost, and finds the least work that
lets each team start.

**Live demo: [rag-pilot-go-live-desk-demo.tanglement.dev](https://rag-pilot-go-live-desk-demo.tanglement.dev)**

The customer, its documents and its teams are invented.

![Agreed questions by pipeline step, with the step where each answer is lost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rag-pilot-go-live-desk/docs/screenshot.png)

## Try it

1. The first screen says **Nobody can open yet**: 13 of 20 agreed questions fail, and in 8 the prompt holds text the asker may not read. Open **q2**. The cut went through the Zone 4 row, so its price is in another piece.
2. Press **Find the least work**. Within 3 days, 190 of 500 people can start. With 1.5 days more, 500 can. Each change lists what fails without it.
3. On the second plan press **Try this plan**, then set **Passages in the prompt** to 3. Open **q3**: the filter removed three restricted passages after the search, and the right one was ranked fourth.
4. Set **Restricted text must be filtered** to *inside the search*. The second plan now takes 6.5 days, because the filter inside the search is 3 days of work.
5. At the bottom, press **Write the note**: who opens, who waits, the work, the cost and what still fails.

## Screens

| Screen | What it does |
|---|---|
| Go-live check | Questions by step, settings, plans, each single change, and the note |
| Documents | Add, edit or upload text, say who may read it and what replaces it |
| Questions | The agreed questions with their source and facts, and the customer's glossary |
| Teams and effort | Team sizes, days of work for each setting, prompt cost, **Save pilot file** and **Open pilot file** |

## How the AI is kept honest

- **The gate does not ask a model for its opinion.** An answer passes when one piece of the source holds the agreed facts, reaches the prompt, and has no restricted or replaced text beside it. How a model words the answer is not part of the gate.
- **Plans come from running the settings, not from guessing.** The plan tries the 1,296 mixes of eight settings that keep the filter rule. It opens the most people within the days and the cost ceiling, with the fewest failures and the least work. The days are your estimates.
- **Some questions are held back.** They do not steer the plan. They check it afterwards, and a team opens only when its own held-back questions pass too. The sample has only five.
- **Restricted text is not sent to a model.** If the prompt holds a passage the asker may not read, **Answer this question** refuses and names the document. This relies on the readers ticked for each document.
- **Code checks the numbers in a model's answer.** They must be in the passages it names. A wrong sentence without a number can still get through. When the check fails, the best matching sentence is quoted, and the screen says so.

![Two plans with the reason for each change, and a question that the filter after search left with an empty prompt](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rag-pilot-go-live-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, keeps the workspace] -->|whole workspace| A[FastAPI]
  A --> I[Cut and index: vectors and BM25]
  I --> T[Trace: where the answer is lost]
  T --> P[Plan: every allowed combination]
  T --> N[Note for the steering group]
  T -->|prompt without restricted text| M[Model, optional]
  M --> C[Check, or quote by rule]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Retrieval | Own BM25, reranker and vector search, with NumPy for the vectors |
| Front end | Plain JavaScript modules and CSS, no build step |
| Model | Optional: a gateway that answers `/v1/chat/completions`, needs no key and picks the model itself |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
# export LLM_GATEWAY_URL=http://localhost:4000   # optional, your gateway
PYTHONPATH=src uvicorn golive.main:app --port 8080
```

## Technical details

- **Privacy:** your changes stay in your browser. Each request carries the whole workspace, and the server does not store it. **Answer this question** sends that question and its passages to the model, if one is connected.
- **Vectors:** they are built from the documents themselves (TF-IDF reduced to 24 dimensions). A hosted embedding model will rank differently.
- **Refusal rule:** it measures how much of the question, by rare words, the best passage covers.
- **Cost:** the average prompt of the questions not held back, at four characters a token plus 300 for instructions, times questions a month and price. The reply is not counted.
- **Limits:** 40 documents of 8,000 characters, 80,000 characters in all, 1,100 pieces and 40 questions. A document with no reader ticked is open to nobody.
- **Tests:** loss steps and plans against tables written by hand, and the sample end to end with a wrong, a failing and a missing model.
- **Not included:** sign-in, PDF or Office files, live connectors, latency, and defence against instructions hidden in documents.
