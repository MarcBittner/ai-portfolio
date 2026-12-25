# Graph RAG path tracer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://graph-rag-path-tracer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A buyer asks which products depend on one supplier, but the answer is split across two
documents, and a search over text finds only the first. This app answers the same question
both ways, side by side, and shows the chain of facts behind the graph answer.

**Live demo: [graph-rag-path-tracer.demo.tanglement.ai](https://graph-rag-path-tracer.demo.tanglement.ai)**

The suppliers, parts, products, customers and the links between them are invented.

![Text retrieval and graph retrieval answering the same question](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/graph-rag-path-tracer/docs/main.webp)

## Try it

1. The page opens on the question about Orrin Electronics. Text retrieval returns three notes and finds no products. The graph returns three products, each with its supplier, part and product path.
2. Press **Ask the model to write the query**. With no model gateway, the page says the rule planner wrote the query.
3. Press **Three hops: which regions does the Irrigation Pump IP-40 depend on?**, then **One hop: which components does Kestrel Alloys supply?**, where text retrieval does fine.
4. Under **Write or break a query yourself**, press **Run query**. It is refused because `PART_OF` does not run from a supplier. Change that step to `[:SUPPLIES]->(:Component)-[:PART_OF]->` and run it again.
5. Press **Run evaluation** to compare the two methods by the number of steps a question needs.

## What it does

| Part | What it does |
|---|---|
| Ask a question | Sample buttons or your own words, answered by a model query or the rule planner |
| Text retrieval only | Shows up to three notes by weighted word overlap, and the names of the wanted kind in them |
| Graph retrieval | Shows each query attempt, the checks on a rejected one, the answer and the paths |
| Write or break a query yourself | Runs a query of up to 600 characters through the same checks |
| Evaluation | Ten hand-labelled questions of one, two and three steps, plus query checks |
| Graph | Lists the schema and the names in the graph |

## How the AI is kept honest

- **A query is checked before it runs, and a failing one is not run.** The checks cover shape, labels, directions between labelled nodes, exactly one node with a non-empty name that is in the graph, and the returned variable. The limit: a well-formed query that answers a different question passes.
- **The query engine reads the graph and has no write step.** The limit: it is a small part of Cypher, one path of one to three relationships.
- **The model's wording passes a name match before it is shown.** A graph name found in it must be on a returned path, and each answer item must appear. The limit: this matches text, not statements. A false sentence, a split name or a name from outside the graph can pass.
- **A model query that fails gets one retry, then the rule planner takes over.** The page shows the rejected attempts. The limit: the planner has a template only for some pairs of starting point and wanted thing.

![A query refused with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/graph-rag-path-tracer/docs/after.webp)

To use a model, set `LLM_GATEWAY_URL` to a gateway and press **Ask the model to write the query**.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> T[Text retrieval over notes]
  A --> P[Rule planner]
  A -.optional.-> G[Model gateway]
  P --> V[Query checks]
  G --> V
  V --> X[In-memory graph]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, uvicorn |
| Graph | Python lists in memory, queried with a Cypher subset |
| Page | One static HTML file with its own script |
| Model | Optional chat completions gateway, called with urllib |
| Tests | pytest, with the FastAPI test client |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. Run these from the repository root.

```bash
cd projects/graph-rag-path-tracer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m graphpath.evaluate
uvicorn graphpath.api:app
```

Then open http://127.0.0.1:8000.

## Technical details

- **Privacy:** a request for a model query sends the question to the gateway, if one is set. Later calls can add rejection reasons and path facts.
- **Data:** 27 nodes and 35 relationships, with one plain note for each relationship. Both methods work from these facts.
- **Evaluation:** text retrieval scores 2 of 3 on one-step questions, 0 of 4 on two and 0 of 3 on three. The graph answers all ten with the rule planner, so no model is measured.
- **Paths:** the page draws up to 14 and counts the rest.
- **Failures:** if the gateway refuses the connection or returns an error status on the query call, the rule planner takes over. On the wording call, a template answers.
- **Not included:** a graph database, and building the graph from documents.
