# Imagery API authorization gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://imagery-api-authz-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team selling satellite imagery needs to know that one customer cannot download what another paid for.
This app writes those worries down as requests, and fails a build when a code change lets a bad one through.

**Live demo: [imagery-api-authz-gate.demo.tanglement.ai](https://imagery-api-authz-gate.demo.tanglement.ai)**

The customers, imagery and code changes are invented.

![A change that speeds up downloads fails the build, with the request that got through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/imagery-api-authz-gate/docs/main.webp)

## Try it

1. Keep **Cache scene lookups to speed up downloads** selected and press **Run the CI gate**. The build fails: a different customer can now download a licensed scene.
2. Press **Apply the fix and rerun**. The build passes.
3. Pick **Add a bulk download endpoint** and press **Run the CI gate**. It fails because the new route has no threat model entry.
4. Press **Write the comment**, then **Show a bad draft being caught**. The second shows a draft that was rejected.
5. Press **Score the gate on all six pull requests** to compare the gate with a simple scan of the diff.

## What it does

| Part | What it does |
|---|---|
| Open a pull request | Runs the gate on a sample change and shows the diff and build log |
| Review comment for the developer | Explains a failed build to the person who made the change |
| The threat model the gate runs | Lists routes and their risks |
| Threat model a design before it is code | Suggests threats for a design note |

## Why it is built this way

- **Threats are written as requests.** Each entry lists calls that should be refused or allowed, and the gate runs them. The limit: only the listed calls are tried.
- **A fix has to keep real users working.** Each entry also has a call that should succeed. The limit: other legitimate uses are not checked.
- **A new route needs a threat model entry.** Without one the build fails, and no call is sent to that route. The limit: a removed route passes silently.
- **The model does not decide the build.** The gate runs without a model. The limit: the model can still write a wrong comment, and the check on it is narrow.

A rejected draft gives way to a fixed template.

![A draft calling a failed change safe is rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/imagery-api-authz-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  C[Command line] --> G[Gate]
  A --> G
  G --> P[Sample changes]
  G --> T[Threat model]
  G --> S[Imagery API functions]
  A -.optional.-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with an inline script |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/imagery-api-authz-gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m imgauthz.gate
uvicorn imgauthz.api:app --port 8080
```

Open port 8080. `python -m imgauthz.gate --pr cached-download` exits with 1. `ci/authz-gate.yml` is a sample workflow to copy.

## Technical details

- **Sample API:** plain Python functions that the gate calls directly. No HTTP server, login or database sits behind them.
- **What counts as refused:** a refusal, a not-found error, or one of four common Python errors such as a missing key. A crash can therefore pass a check.
- **Sample changes:** six, four unsafe and two safe. The gate blocks the four unsafe ones. The diff scan blocks three of them and one safe change.
- **Design notes:** keyword rules match exact words, so a plural can be missed. With a model, only threat ids from a fixed list are kept.
- **Model data:** with a gateway set, **Write the comment** sends the failed checks and diff, and **Threat model it** sends your note. Both send a visitor address. A malformed reply can end in a server error.
- **Not included:** login, rate limits, or any threat the model file does not name.
