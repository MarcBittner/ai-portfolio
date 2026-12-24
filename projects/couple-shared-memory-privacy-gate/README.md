# Shared money memory for a couple, with private notes held back

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://couple-shared-memory-privacy-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Two partners keep money facts in one place. Some are shared and some are private to one of
them. This app answers a question using what the person asking may see, taking the newest
entry when there are several.

**Live demo: [couple-shared-memory-privacy-gate.demo.tanglement.ai](https://couple-shared-memory-privacy-gate.demo.tanglement.ai)**

The couple and every amount are invented.

![The memory store, a question and the checked answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/couple-shared-memory-privacy-gate/docs/main.webp)

The demo screen shows the whole store, private notes included, so you can see what is held back.

## Try it

1. Pick **How close are we to the deposit?** and press **Run it**. The answer uses the savings statement from November, not the one from September.
2. Press **Show the answer to the asker (simulated)**. This records a simulated approval.
3. Pick **Asking about the other partner's private note** and press **Run it**. The answer says there is nothing in the shared memory about that.
4. Pick **Two partners entered different numbers** and press **Run it**. No answer is proposed, and the page says to ask both partners.
5. Press **Answer from the other partner's private note** under **Bad proposals**. It is rejected.

## What it does

| Part | What it does |
|---|---|
| Cases | Five invented questions, each with a fixed asker |
| Run it | Builds the answer by code alone |
| Ask the model first | A model writes the answer, then code checks it; not asked on the conflicting case |
| Bad proposals | Five hand-written wrong answers you can send to the checker |
| Audit | Recorded decisions |
| Eval (offline, reproducible) | Runs the five cases and five wrong answers and shows each result |

## How the AI is kept honest

- **Hidden values are left out of the model request.** The listed facts are shared ones and the asker's own. The question can still name a hidden fact, without its value. This covers the model request, not the demo screen.
- **Cited facts and values are checked by code.** A model answer is shown as its own only if it cites the newest visible entries and gives their values. Its sentence is not compared with those values, so the wording can state a different number.
- **Naming a hidden fact is caught, in part.** An `answer` field with the words "student loan balance", spaced like that, is rejected when that fact is hidden. Some other spellings and hints, such as "Sam owes money on a loan", get through.

The conflicting case is marked by hand in the data. The code does not detect conflicts on its own.

![A wrong answer rejected with the check that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/couple-shared-memory-privacy-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A --> F[Facts in code]
  F --> D[Answer built by code]
  F -.visible facts only.-> M[Model gateway]
  M --> V[Verifier]
  D --> V
  V --> P[Answer on the page]
  P -->|approve or reject| L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest, plus an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/couple-shared-memory-privacy-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to make **Ask the model first** reach a model. Without it the page says no model answered, except on the conflicting case, where no model is asked.

## Technical details

- **Privacy:** there is no sign-in. The asker is set by the case, not by who is visiting. This shows a filtering rule, not access control.
- **Facts:** eight entries written in the code, each with an owner, a date and a source.
- **Model call:** a reply labelled as the gateway's offline tier counts as no answer. A rejected reply falls back to the code-built answer.
- **Wrong shapes:** a reply whose content is null or a wrongly typed field can make the request fail instead of falling back.
- **Limits:** the audit list is shared by all visitors, held in memory and lost on restart. After 200 runs, two people using it at once can approve each other's run. There is no way to add or edit facts.
- **Eval:** the cases were written for this project, so a pass says nothing about how good a model is.
