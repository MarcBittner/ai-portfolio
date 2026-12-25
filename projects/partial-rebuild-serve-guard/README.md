# Which product pages are safe to serve after a failed rebuild

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://partial-rebuild-serve-guard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A shop rebuilds its product pages each night, and one night the job dies halfway. This app
proposes for each page whether to serve the new build, keep the old cached copy or take it
down, when the true prices are known, and checks the proposal before you approve it.

**Live demo: [partial-rebuild-serve-guard.demo.tanglement.ai](https://partial-rebuild-serve-guard.demo.tanglement.ai)**

All pages and prices are invented.

![A failed rebuild run listed page by page with the sample cases](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partial-rebuild-serve-guard/docs/main.webp)

## Try it

1. The first case, "The rebuild died 60% of the way through", is selected. Press **Run it** to see a call for each page, the checks and the follow-up steps.
2. Press **Apply to the serving cache (simulated)**. The **Audit** table gets a row and nothing outside the app changes.
3. Press **Keep serving the cached page whose price changed**. The answer is rejected, naming page p-104 and both prices.
4. Select **The price feed itself is missing** and press **Run it**. The app proposes no change and says to freeze the cache and page the owner.
5. Select the first case again and press **Ask the model first**. Read the Model line above the result.

## What it does

| Part | What it does |
|---|---|
| Cases | Five sample rebuild runs, listed page by page |
| Run | When source prices are known, the built-in rule picks serve new, keep cached or pull for each page |
| Model | Optionally asks a small or free model for the same decisions |
| Bad proposals | Six hand-made wrong answers to try against the checks |
| Audit | Lists approvals and rejections of verified answers |
| Eval | Shows pass or fail for the sample cases and the wrong answers |

## How the AI is kept honest

- **The model only proposes.** Its answer must give each page of the run one of three actions. An accepted answer matches the built-in rule page for page. The limit: the check shows agreement with the rule, not that the rule is right.
- **A served price must match the source.** A proposal that keeps or ships a different price is rejected. The limit: it compares the prices written in the case and does not read real pages.
- **A cached copy older than 48 hours is not served.** This holds even when its price did not move. The limit: the age is a number given in the case.
- **A missing price feed gets no automatic call.** The model is not asked and there is nothing to approve. The limit: that case is marked by hand in the code, which does not detect a missing feed itself.
- **A checked model answer is labelled.** The label shows the tier and model the gateway reports. The limit: the app cannot verify those names.

![A verified answer with each check and the follow-up steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partial-rebuild-serve-guard/docs/after.webp)

The rule is short. A page gets the new build only if the build finished and its price equals
the source. Otherwise the cached copy stays if there is one, it is at most 48 hours old and its
price equals the source. Otherwise the page is pulled. The follow-up list gives pages to
re-run when a build failed or was not reached or a page was pulled, and adds a line to alert
the owner when a build said it was fine but shows the wrong price.

For a case with known prices, if no model is configured, the gateway cannot be reached, or the
model replies in plain text with no JSON object, the built-in answer is shown and the page says so.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Built-in rule]
  A -->|optional| G[Model gateway]
  R --> V[Checks]
  G --> V
  V --> U[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and uvicorn |
| Screen | One HTML page with its script inline |
| Model | A gateway with a chat completions interface, set by an address |
| State | In memory |
| Tests | pytest, with a stand-in gateway for model replies |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/partial-rebuild-serve-guard
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Set LLM_GATEWAY_URL before the last command to let the app ask a model.

## Technical details

- **Privacy:** there are no accounts. The audit list is shared by visitors. When you ask the model, the gateway receives the case text and an address taken from your request, as a visitor id.
- **Simulated:** approving records a row. No cache is changed and no alert or rebuild is started.
- **Memory:** the app keeps at most 200 runs and shows the last 50 audit rows. After 200 runs, new runs share one id, so an approval can apply to another visitor's newer run.
- **Model limits:** the app asks for replies of at most 260 tokens.
- **Data:** the five cases are written into the code.
- **Not included:** a real rebuild job, a real cache, or any link to a price system.
