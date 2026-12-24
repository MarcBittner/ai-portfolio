# Release checks that give the same answer on a laptop and in a pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://laptop-to-prod-gates.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Code that works on a developer's computer can still fail in production. This tool checks a
Python service against release rules and names a file and line with each failed check.

**Live demo: [laptop-to-prod-gates.demo.tanglement.ai](https://laptop-to-prod-gates.demo.tanglement.ai)**

The services and their team are invented, and nothing is deployed.

![A service blocked from production with its failing checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/laptop-to-prod-gates/docs/main.webp)

## Try it

1. The page opens on **Visit scheduler API (works on my machine)**, where five of eight checks fail. Click a file and line under a finding to jump there in the editor. Edit it and press **Run gates**.
2. Switch **Promote to** `staging`. Three of the failures belong to production and disappear.
3. Press **Ask the model** for a short answer to why the service cannot ship.
4. Press **Care plan API (on the standard path)**. It passes. Switch back to `prod` and press **Promote (simulated)** with no name: it is refused. Type a name and press again.
5. Press **Run the labelled breakages** to see the checker tried against planted faults.

## What it does

| Part | What it does |
|---|---|
| Run gates | Runs eight checks over the service files up to the chosen environment |
| Why can't I ship? | Gives a short note on what blocks the release |
| Promote (simulated) | Refuses a failing service, and a production release without a name |
| Same command, laptop and CI | Shows the command line for both places |
| Run the labelled breakages | Damages a clean service and checks that the right gate fails |

## How the AI is kept honest

A model only words the answer to why the service cannot ship. Without a model gateway, code writes it.

- **The checks decide, not the model.** Passing and failing come from the rules, and the model words the result afterwards. The limit: its wording can still be wrong.
- **Some model replies are thrown away.** A reply over 700 characters is dropped, and so are many replies with a number or file name that the findings lack. The limit: this is a rough text match, so an invented tool passes.
- **Production includes the earlier environments.** A check for `prod` also reads the dev and staging settings. The limit: it reads the simplified files shown in the editor, not a whole repository.
- **One function gives the verdict.** The command line and the web page call it, and the verdict id is a hash of the target and the results. The limit: two different sets of files with the same results share an id.

![The labelled breakages with the gate that caught each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/laptop-to-prod-gates/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  T[Terminal] --> C[promogates command]
  A --> E[Gate engine]
  C --> E
  A --> W[Plain-words note]
  W -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, PyYAML |
| Page | One static HTML file with its own script |
| Model | Optional gateway, set by `LLM_GATEWAY_URL` |
| Storage | No database |
| Tests | pytest and a set of labelled breakages |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/laptop-to-prod-gates
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m promogates.evaluate
promogates sample visit-scheduler svc
promogates check svc --to prod   # exits 1: the sample is blocked
uvicorn promogates.api:app --port 8043
```

Then open http://localhost:8043 in a browser.

## Technical details

- **Gates:** Python version, pinned dependencies, secrets by reference, matching settings, one image digest, Kubernetes limits, probes and replicas, event safety, and Datadog tags and monitors.
- **Secret check:** it looks at key names in the `env` block of the settings files. A secret under an innocent name gets through.
- **Image check:** it compares the digest text. It does not ask a registry or a build.
- **Approval:** the approver name is not checked against anyone.
- **Command exit codes:** 0 for a pass and 1 for a failed gate. A missing settings file or broken YAML exits 2.
- **Input limits:** the server refuses a POST that declares more than 40,000 bytes, or carries more than 20 files.
- **Privacy:** there is no database. When a gateway is set, it receives text built from the findings, with the service name and target, and any visitor id header on the request. A finding can quote a line of a file.
- **Model replies:** with no gateway set, code writes the note. Some gateway failures and replies can still cause an error.
- **Tests:** pytest covers the gates, the labelled breakages, the command line, the promotion rules, the reply check and the web routes.
- **Not included:** real deployment, rendered Helm templates and arbitrary repository layouts.
