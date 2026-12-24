# Identity threat-model assistant

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://identity-threat-model-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A team building a sign-in or admin access feature needs to know what could go wrong before it ships. This app reads a short written design, lists the threats that apply, tracks each open one, and says whether the release is blocked.

**Live demo: [identity-threat-model-assistant.demo.tanglement.ai](https://identity-threat-model-assistant.demo.tanglement.ai)**

The sample designs are invented.

![A blocked release with the open threats and the sentence that raised each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-threat-model-assistant/docs/main.webp)

## Try it

1. Press **Threat model: AI agent asks for production access**. The page says BLOCK and lists 7 threats, each with the sentence that raised it.
2. On a red threat, type a ticket and owner in the note box and press **Plan**. Then type the evidence in the box and press **Verify**. An empty box is refused.
3. Press **Make tickets** to get text for the unfinished threats.
4. Press **Ask the model for one more threat**. The page shows the model's suggestion or the reason there is none.
5. Pick the second sample in the list, the one marked well designed. Each threat quotes the sentence that covers it, and the page says SHIP.

## What it does

| Part | What it does |
|---|---|
| Build threat model | Matches your design text, or a sample, against 12 identity threats |
| Release gate | BLOCK, SHIP, or SHIP WITH ACCEPTED RISK, with the reason |
| Plan, Verify, Accept risk | Marks a threat the design does not cover, with a note, in any order |
| Make tickets | Turns open and planned threats into text for a defect tracker |
| How well do the rules do? | Scores the rules on labelled designs |
| Threat library | Each threat with its severity, mitigation and pipeline check |

## How the AI is kept honest

- **Rules decide the threats and the gate.** A threat applies when a sentence of the design matches its trigger pattern. It counts as covered when a sentence matches a control pattern. The match is on wording, so "Admins do not redact anything" counts as a redaction control.
- **The model can add one suggestion, and it must quote the design.** The quote needs four words or more that appear in your text once both are lowercased and punctuation becomes spaces, so a cut-off end word still matches. Code does not check that the suggested threat makes sense or follows from the quote.
- **A repeated title is turned down.** A suggestion sharing 70% of the words of a listed threat's title is rejected. The same idea in other words gets through.
- **Moving a threat on needs a note.** The server wants at least 8 characters, not counting spaces at the ends, to mark it planned, verified or accepted. It does not check what the note says or who wrote it.
- **Open or planned high threats block the release.** So does any open threat of lower severity. Accepting the risk with a note unblocks a threat without evidence. Once nothing else blocks, the page says SHIP WITH ACCEPTED RISK. A design that matches no trigger gets SHIP with zero threats, so read that as "not recognised".

![A well designed feature, with each threat covered and the release allowed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-threat-model-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[model.py: rules and gate]
  D[threats.json] --> M
  A --> E[evaluation.py]
  S[designs.json] --> E
  A --> H[(Threat models in memory)]
  A -->|on request| G[gateway.py]
  G --> X[Model gateway]
  X -->|reply| C[model.py: quote check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| Rules | regular expressions in a JSON library |
| Model | Optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Storage | memory only |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. The page is then at http://localhost:8080.

```bash
cd projects/identity-threat-model-assistant
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
python -m itma.evaluation
uvicorn itma.api:app --port 8080
```

## Technical details

- **How well the rules do:** six designs were used while writing the rules and score 100% precision and recall. That only shows nothing has regressed. Four more are marked held out: 100% recall and 71% precision, with two false alarms. A reviewer still reads the design.
- **Eval floor:** `python -m itma.evaluation` exits 1 if precision or recall on the first set drops below 0.9.
- **Privacy:** design text is held in memory, up to 200 threat models. Anyone who has a model's id can read its tickets and change its statuses. There is no sign-in. With a gateway set, the model button sends it the design and listed threat titles, plus the visitor address if a proxy supplied one.
- **Model call:** one request with a 110-token cap, run in the background. If a gateway that is not marked offline replies with null content, the job never finishes and the page gives up waiting.
- **Input:** design text is 20 to 4,000 characters.
- **Threat library:** `src/itma/data/threats.json` holds 12 threats, each with a STRIDE category, severity, patterns, mitigation and pipeline check.
- **Not included:** a database or code scanning.
