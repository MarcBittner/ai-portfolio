# Matching a visa applicant's documents to the legal criteria

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://petition-evidence-criteria-mapper.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A visa for people of extraordinary ability turns on documents: enough different legal
criteria, each backed by a passage a lawyer can check. This app maps a client's documents to
those criteria, quotes the passage for each and counts them.

**Live demo: [petition-evidence-criteria-mapper.demo.tanglement.ai](https://petition-evidence-criteria-mapper.demo.tanglement.ai)**

All clients, documents and figures are invented. Nothing is filed, and the send button only records a decision.

![Documents mapped to criteria with quotes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/petition-evidence-criteria-mapper/docs/main.webp)

## Try it

1. Open the page. **A machine-learning researcher with a full file** is selected. Press **Run it**: four documents are mapped, the lease and the holiday card are left out.
2. Press **Send mapping to the reviewing attorney (simulated)**. The **Audit** box records it.
3. Press **Three exhibits, only two criteria**, then **Run it**. Two awards and one article count as two, so it needs more evidence.
4. Press **Ask the model first**. A **Model:** note says what happened to the model's answer.
5. Under **Bad proposals**, press an entry. It is rejected and the failed check is shown.

## What it does

| Part | What it does |
|---|---|
| Cases | Four invented clients with their documents |
| Mapping | Each supporting document, its criterion and a quoted passage |
| Checks | What the code compared, one line per check |
| Review packet | The mapping plus next steps, or what to ask the client for |
| Bad proposals | Five wrong answers written by hand |
| Audit and eval | Decisions taken, and the offline test results |

## How the AI is kept honest

- **A quote must be word for word from its document.** A passage that is not in the text fails. The check does not judge length, so a very short fragment passes.
- **The answer key is written by hand.** Each invented document is labelled with a criterion or as noise. A model mapping is accepted only if it maps the labelled documents to their labels, so this works on these four cases, not on new files.
- **The count is of different criteria.** Code computes it from the labels, with three as the bar. A model whose count differs from that is rejected.
- **A failed answer is not used.** The page then shows the rule-based mapping and says why the model's was rejected.

![A wrong mapping rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/petition-evidence-criteria-mapper/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> E[Run logic]
  E --> R[Labels and checks]
  E --> G[Model gateway]
  A --> L[(Runs and audit in memory)]
  A --> V[Offline eval] --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Checks | Python |
| Page | One static HTML file |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/petition-evidence-criteria-mapper
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Open http://127.0.0.1:8080. Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Criteria:** the eight the app knows are awards, membership, press, judging, original contributions, scholarly articles, critical role and high salary. The bar is three.
- **Next steps:** fixed wording. When short, the packet names the first three criteria not yet covered, in list order, not the ones most likely to be met.
- **Model calls:** without a gateway, when its offline tier answers or when a text reply holds no JSON, the page shows the rule-based mapping. A reply of an unexpected shape can cause a server error.
- **Storage:** runs and decisions are held in memory and lost on restart. Past 200 runs, new ones share an id and overwrite each other.
- **Privacy:** in model mode the documents go to the gateway, with a visitor id taken from the `X-Forwarded-For` header or the connection.
- **Eval:** nine rows: four cases and five wrong proposals. It tests the checks on these cases, not legal judgement.
- **Not included:** document upload, real petitions or legal advice.
