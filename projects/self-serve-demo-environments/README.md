# Demo environments a sales engineer can start alone

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://self-serve-demo-environments.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that sells a server platform needs a working demo on short notice, and nobody has time
to set one up by hand. This app turns call notes into a demo plan, checks cost and approval
rules, and gives each environment a delete time.

**Live demo: [self-serve-demo-environments.demo.tanglement.ai](https://self-serve-demo-environments.demo.tanglement.ai)**

The data is invented and no cluster is created.

![Call notes turned into a demo plan and a request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-serve-demo-environments/docs/main.webp)

## Try it

1. On **1. Launch a demo**, press **Prepare my demo**. The sample notes become scenarios, a draft opening and a filled-in request below.
2. The request says it is not allowed yet, because real GPU hardware needs a named approver. Type a name such as Lee in **GPU approver** and press **Check this request**.
3. Press **Spin it up (simulated)**. The environment appears under Running environments.
4. Press **Move the clock 4 hours**. It has expired, and the log says how many resources were removed, and the cost.
5. Open **4. Contribution gate** and press **A rushed Friday fix**. It is blocked, with each failed check listed.

## Screens

| Screen | What it does |
|---|---|
| Launch a demo | Plans from call notes, checks a request, shows running environments and the log |
| Scenario library | Eight capabilities, each with a script, sample workload and fallback recording name |
| Release readiness | Shows which scenarios the next release would break, and the setting to change |
| Contribution gate | Runs checks on two sample pull requests |
| Eval | Scores the phrase matcher on labelled call notes |

## How the AI is kept honest

- **Code decides what may be created.** Hours, cost cap, team budget, GPU approver and a per-user limit on running environments are plain rules, checked again on create. Names are typed in and not verified, and reloading the page starts a fresh fleet.
- **Model picks are held to the library.** A scenario that is not in it is dropped, and rule matches come first. An opening with a plain digit in it, or over 400 characters, is replaced by a template. A promise written in words would pass.
- **No match means no new plan.** If neither the phrase rules nor the model names a scenario, the app says so and drafts nothing. A model can still name one for notes that are not about a demo.
- **Each environment has a delete time.** It is set on create, with a list of what was made. Time here moves only when you press the clock button.

![The contribution gate blocking a rushed pull request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/self-serve-demo-environments/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[Phrase matcher]
  A -->|optional| G[Model gateway]
  M --> P[Draft plan]
  G --> P
  A --> R[Request rules]
  R --> F[In-memory fleet and log]
  R --> Y[Kubernetes and Argo CD manifest text]
  A --> Q[Release and pull request checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Output | Manifest text for a namespace, quota, network policy and Argo CD ApplicationSet |
| State | In memory |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional.

```bash
pip install -e ".[dev]"
python -m pytest -q
python -m demoenv.evals
uvicorn demoenv.api:app --port 8080   # http://127.0.0.1:8080
```

The gateway request carries no key and no model name.

## Technical details

- **Files:** `library.py` holds the scenarios, `env.py` the rules and fleet, `release.py` the release and pull request checks, `assist.py` the matcher and model call.
- **Privacy:** when a model is set, the gateway receives the call notes and a visitor address from the request. Do not paste real notes.
- **Limits:** notes over 600 characters are refused. The app keeps 200 sessions and drops the oldest.
- **Eval:** the phrase matcher gets 15 of 18 labelled notes right, and tests require at least 75%. It does not score the model.
- **Release check:** pressing the apply button marks rows as fixed. No file is changed.
- **Pull request gate:** the two samples are built in. The page has no way to submit another.
- **Errors:** a gateway reply of an unexpected shape can cause an error.
- **Not included:** no real clusters, licences, sign-on or prices.
