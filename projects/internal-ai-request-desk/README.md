# Internal AI request desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://internal-ai-request-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams across a drug company ask one engineer for AI tools. This app ranks the requests,
lets you try and test an agent for three of them, and holds
back release until its tests pass.

**Live demo: [internal-ai-request-desk-demo.tanglement.dev](https://internal-ai-request-desk-demo.tanglement.dev)**

All data is invented.

![The request queue and the top request with its controls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/internal-ai-request-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Find the right step when a filling line deviates**. You see the parts of its score and the data it needs.
2. With the three boxes under **Controls** unticked, press **Fill weight is out of range on Line 2. What do I do?** The answer cites SOP-FILL-012 v2, a superseded procedure.
3. Press **Run test cases**: 3 of 6 test cases pass. Press **Request release** and it lists what is missing.
4. Tick the three boxes, press the same question again (it now cites SOP-FILL-012 v4), and press **Run test cases**: 6 of 6.
5. Type a name in **Business owner** and in **Quality reviewer**, then press **Request release**. You get a playbook entry that lists what is still open before real use.

Visitors share one copy of the data.

## What it does

| Part of the page | What it does |
|---|---|
| Requests, best first | Queue with score and stage, and a form to add a request |
| Scope | The problem, the data, and the parts of the score |
| Try the agent | Three controls, sample questions, a free question and the steps taken |
| Test it | The chosen agent's test cases, with what each answer must do |
| Release it | The release check and the playbook entry |

## How the AI is kept honest

- **The three controls are code, not prompt text.** One searches current documents, one refuses when too few question words match, one hands decisions to a person. The limit: an unrelated document can pass the word match, record answers skip it, and decisions are spotted by a list of English phrases.
- **Model wording is checked before it is shown.** It is kept only if it cites the source id and each run of digits in it occurs in the source text. The limit: words are not checked, and a short number can match inside a longer one.
- **Release tests run without a model.** The same controls give the same results. The limit: they do not test the wording a model writes for live answers.
- **Release is judged on the last test run.** All cases must pass with the needed controls on, and an owner must be named, plus a reviewer for regulated work. The limit: any short text that is not blank counts as a name, and there is no sign-in.

![Test cases and the release check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/internal-ai-request-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Requests and test results in memory]
  A --> G[Agent: controls and tools]
  G --> D[Invented documents and tables]
  G -->|optional| M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Model | Optional, set by `LLM_GATEWAY_URL` |
| Search | A weighted word search in Python |
| Page | HTML, CSS and JavaScript with no framework |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn requestdesk.app:app --port 8080
```

Then open port 8080 on your own computer. FastAPI lists the API at `/docs`.

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to use one; the request carries no key and no model name. The model gets the question and data from the chosen agent, including one source document when it writes an answer. Without a model, fixed rules pick the tools and the answer quotes the source.
- **Privacy:** there is no sign-in. Do not type real data into a public copy.
- **Data:** invented, held in memory, and reset on restart. The data source names are labels only.
- **Tests:** they cover the cases with and without controls, the superseded document, the release check, and bad model replies.
- **Not included:** real data connections, stored history or access rights per user.
