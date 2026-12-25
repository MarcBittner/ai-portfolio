# Storage design security review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://storage-design-security-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Fixing a security flaw is cheapest while the feature is still a written plan. Paste a short
design for a file storage feature, and this app lists likely flaws, the sentence behind each
one, and what to change first.

**Live demo: [storage-design-security-review.demo.tanglement.ai](https://storage-design-security-review.demo.tanglement.ai)**

The three sample designs are invented and describe no real system.

![A design marked for redesign, with each flaw and the sentence it quotes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-design-security-review/docs/main.webp)

## Try it

1. Press **1. A public upload relay with open doors**. The verdict is "REDESIGN BEFORE CODING", and each finding quotes a line.
2. Press **2. A certified write path with one gap**. One finding is left, about the cache, beside the controls found.
3. Press **3. Private sharing that is not private**. It flags encryption done on the server and a signature that never expires.
4. Press **4. Score the reviewer on labeled cases**. It shows results per flaw, including a case the rules miss.
5. Press the second button again, add the sentence "The cache is keyed by content hash." to the design, and press **Review this design**. The finding closes.

## What it does

| Part | What it does |
|---|---|
| Design doc | Pick a sample, edit it or paste your own |
| Trust boundaries | The parties recognised and the boundaries at risk |
| Fix in this order | Findings by severity, with a change to make and a question for the author |
| Already handled | Lines the rules took to state a control |
| Eval | Scores the rules on labeled cases |

## How the AI is kept honest

- **Code decides the verdict.** The rules give it, and model suggestions are listed apart. Limit: the rules match wording, so unusual phrasing can be missed.
- **A finding comes with a quoted line.** Limit: a line that says a feature is absent can still raise one.
- **A model suggestion needs a line number.** Rows with no number, or one past the last line, are dropped, and at most three are shown. Limit: the number is checked, not whether that line supports the risk.
- **The eval shows its misses.** Twenty-one cases written with the rules gate the tests. Seven with other wording are only reported. Limit: the first set says little about accuracy.

![The score page with known cases and held-out wording, including a missed case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storage-design-security-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Sentence splitter and flaw rules]
  R --> V[Verdict and findings]
  A -->|only if the box is ticked| G[Chat-completions gateway]
  G --> F[Line-number check] --> S[Suggestions, listed apart]
  E[Labeled cases] --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Rules | Python `re` patterns over the sentences of the design |
| Model | Optional, extra suggestions through a gateway |
| Data | No database. Samples and cases are in the code |
| Tests | pytest, plus the labeled cases |

## Run it

Needs Python 3.11 or later and bash.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/storage-design-security-review
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Open http://127.0.0.1:8041. For suggestions, set `LLM_GATEWAY_URL` before serving. The request carries no API key and no model name, so the gateway must supply them.

## Technical details

- **Flaw classes:** ten, covering read checks, write sign-in, quotas, write quorum, replay, delete rights, encryption on the client, node membership, cache keys and admin credentials.
- **Verdicts:** one critical or three high findings mean redesign first. Other findings mean build with conditions.
- **Privacy:** the app does not store your design. It goes to the gateway only when the box is ticked, as the first 40 sentences, with the address your request reports.
- **Limits:** a design is capped at 8000 characters. A stated control is not checked for correct implementation. A broken model reply can return a server error.
- **Tests:** the eval fails below 0.9 precision or recall on the first set.
