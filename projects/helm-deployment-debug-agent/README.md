# Debug a customer's failing Helm release

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://helm-deployment-debug-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A customer's install has failed and sent you a settings file, some logs and call notes. This
app says what is wrong, drafts a change to the settings, checks that change, and writes the
update to send back.

**Live demo: [helm-deployment-debug-agent.demo.tanglement.ai](https://helm-deployment-debug-agent.demo.tanglement.ai)**

The customers, clusters and logs are invented.

![A diagnosis and patch for a failed upgrade](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/helm-deployment-debug-agent/docs/main.webp)

## Try it

1. Press **Healthy install**. The call notes become requirements and risks, each with the line it came from. No fault is found.
2. Press **Failed upgrade**. Two faults are confirmed by the logs, and a third, a wrong readiness port, shows in the settings before any log does. The patch passes the checks.
3. Press **Load the customer's own attempt**, then **Validate**. It fails, and the failing checks are named.
4. Press **Old cluster**. The chart asks for an API the cluster does not have, so a product case is opened. A missing certificate only the customer can supply keeps the patch from being ready.
5. Under **Write it up**, pick an audience and press **Write**. It can take a while.

## What it does

| Part | What it does |
|---|---|
| Analyze | Requirements, risks and a plan read from the call notes and findings |
| Diagnose | Each fault with whatever log lines and settings point to it |
| Generate patch | A change to the settings, if one is needed, and a table of 12 checks |
| Check your own values | Edit the settings file and validate it |
| Eval | 19 labelled scenarios and 7 patch cases |

## How the AI is kept honest

- **Code decides and the model only writes.** Faults, the patch and ready or blocked come from rules in `engine.py` and `chart.py`. The limit: the rules cover one invented chart.
- **The model's text is checked for numbers.** A reply stating a figure such as 99 that is not in the facts is replaced by a template. The limit: it is pattern matching and its words are not checked, so read it before sending.
- **A log line alone is not confirmed.** A fault the settings and cluster records do not support is marked unconfirmed, gets no fix, and keeps the generated patch from being ready. The limit: the **Validate** button does not read logs.
- **The patch is checked as text.** The generated file is parsed again and then checked. The limit: it is checked against a recorded cluster state, not a live cluster.

![The page after the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/helm-deployment-debug-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py: diagnose and patch]
  E --> C[chart.py: chart model and checks]
  D[data.py: invented customers] --> A
  A --> L[llm.py: write-up and number check]
  L --> M[Optional language model]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic, PyYAML |
| Page | One HTML file with its own script |
| Model | A chat completions service at `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8040. Without `LLM_GATEWAY_URL` the write-up uses the template.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn helmdebug.api:app --port 8040
```

## Technical details

- **Inputs:** three sample customers are built in. You can edit the settings file; the logs and notes cannot be changed.
- **Chart model:** `chart.py` is a small stand-in for one chart. It does not run Helm.
- **Eval:** the scenarios are built on the sample customers, mostly by adding faults, so they test the rules on known cases and say nothing about real clusters.
- **Privacy:** there is no sign-in. With a model service set, a write-up sends computed facts and a caller address read from the request.
- **Tests:** pytest covers the engine, the API and the model check, without calling a model.
- **Not included:** a live cluster, uploading your own logs and sending the write-up.
