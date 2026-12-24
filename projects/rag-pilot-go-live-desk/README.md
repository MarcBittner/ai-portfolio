# RAG Pilot Go-Live Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rag-pilot-go-live-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A document assistant works in the demo and then gives wrong answers in the customer's own test. The engineer
on site has a few days to find out why. This desk shows at which step each answer is lost, and finds the
least work that lets each team start using the assistant.

**Live demo: [rag-pilot-go-live-desk-demo.tanglement.dev](https://rag-pilot-go-live-desk-demo.tanglement.dev)**

The customer, its documents and its teams are invented.

![Agreed questions by pipeline step, with the step where each answer is lost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rag-pilot-go-live-desk/docs/screenshot.png)

## Try it

1. The first screen says **Nobody can open yet**: 13 of 20 agreed questions fail, and in 8 the prompt holds text the asker may not read. Open **q2**. The cut went through the Zone 4 row of the price table.
2. Press **Find the least work**. Within 3 days, 190 of 500 people can start. With 1.5 days more, all 500 can. Each change names the questions that fail without it.
3. On the second plan press **Try this plan**, then set **Passages in the prompt** to 3. Open **q3**: the filter removed three restricted passages after the search, and the right one was ranked fourth.
4. Set **Restricted text must be filtered** to *inside the search*. The plan for everyone now takes 6.5 days, for a reason it states.
5. Press **Write the note** for a summary of who opens, who waits, the work, the cost and what still fails.

## Screens

| Screen | What it does |
|---|---|
| Go-live check | Questions by step, pipeline settings, plans, the effect of each single change, and the note |
| Documents | Add, edit or upload text, say who may read it and what replaces it |
| Questions | The agreed questions with their source and facts, and the customer's glossary |
| Teams and effort | Team sizes, days of work for each setting, prompt cost, and saving or opening a pilot file |

## How the AI is kept honest

- **The gate does not ask a model for its opinion.** An answer passes when one piece of the source holds all agreed facts, reaches the prompt, and has no restricted or outdated text beside it. Questions without an allowed source must be declined.
- **Every combination is run, not guessed.** The plan tries each mix of eight settings that keeps the filter rule. The first plan opens the most people within the days and the cost ceiling, then fails the fewest questions, then takes the least work.
- **Some questions are held back.** They never steer the plan. They check it afterwards, and a team opens only when its own held-back questions pass too.
- **Restricted text is not sent to a model.** If the prompt holds a passage the asker may not read, **Answer this question** refuses and names the document.
- **Code checks the model's answer.** It must name a passage it was given, and every number must be in that passage. Otherwise the best matching sentence is quoted, and the screen says which of the two you are reading and why.

![A plan with the reason for each change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rag-pilot-go-live-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, keeps the workspace] -->|whole workspace| A[FastAPI]
  A --> I[Cut and index: vectors and BM25]
  I --> T[Trace: where the answer is lost]
  T --> P[Plan: every allowed combination]
  T --> N[Go-live note]
  T -->|prompt without restricted text| M[Model, optional]
  M --> C[Check, or quote by rule]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Retrieval | Own BM25, reranker and vector search, with NumPy for the vectors |
| Front end | Plain JavaScript modules and CSS, no build step |
| Model | Any OpenAI-compatible address, optional |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=...   # optional
PYTHONPATH=src uvicorn golive.main:app --port 8080
```

## Technical details

- **Privacy:** your changes stay in your browser. Each request carries the whole workspace, and the server stores none of it. With a model connected, **Answer this question** sends that question and its passages to it.
- **Vectors:** they are built from the documents themselves (TF-IDF reduced to 24 dimensions). They stand in for a hosted embedding model, so ranks will differ from one.
- **Refusal rule:** it measures how much of the question, by rare words, the best passage covers. The reranker works on words too.
- **Effort and cost:** the days for each setting are estimates you can edit. Cost counts prompt text at four characters a token, not the model's reply.
- **Limits:** 40 documents of 8,000 characters, 80,000 characters in all, and 40 questions. A document with no reader ticked is open to nobody.
- **Tests:** loss steps and plans are tested against rankings and tables written by hand. Others run the sample end to end, with a wrong, a failing and a missing model.
- **Not included:** sign-in, PDF or Office files, live connectors, latency, and defence against instructions hidden in documents. The gate checks what reaches the model, not how the model words it.
