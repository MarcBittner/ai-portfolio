# Kubernetes paved road

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A product team needs a new service on a shared Kubernetes platform, and writes the request in
ordinary words. This tool checks it against the platform's rules, writes the setup files,
prices it and drafts a short memo about the cost.

No public demo is running. Run it on your own machine with the steps under Run it. All teams,
prices and quotas are invented, and nothing touches a cluster.

![A blocked request with its findings and monthly cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kube-paved-road-cli/docs/main.webp)

## Try it

1. Start the app and open it. **Cart pricing API (rushed ticket)** is loaded and blocked: one replica, an image tagged latest and an API key in an environment variable.
2. Press **Apply every platform default**. The findings clear and the monthly cost goes up.
3. Press **Check the numbers**. Then change a dollar figure in the memo to $9,999 and press it again. The figure is reported.
4. Type an approver name. On a fresh start, press **Open change (simulated)**, which is refused. Press **Approve**, then open the change again.
5. Press **GPU reranker (over quota)**, then **Apply every platform default**. The GPU quota finding stays and needs a person.

## What it does

| Part | What it does |
|---|---|
| The request | Takes the ticket text, with three sample tickets |
| What was understood | The fields read from the request, their values and where each came from |
| Guardrails | Lists what blocks the request |
| Cost per month | Prices the service and each availability target |
| Memo | A drafted tradeoff note, with a check on its figures |
| Generated files | Deployment and network files, alert rules, cost report, runbook and, when the secrets field reads manager, an ExternalSecret |
| Approve | Records approval, a simulated change and a chained log |
| Eval | Scores the rules against labelled requests |

The same checks run from a terminal with `kpr scaffold`. It exits with code 2 and writes no files when a rule blocks the request. The web page still shows the files of a blocked request.

## How the AI is kept honest

- **Plain code decides what is blocked.** Rules, prices and quotas are ordinary Python. The limit: a model may fill fields the rules did not read, including the team, and the checks use that value.
- **A model memo is checked against the computed figures.** If the check finds a figure with no match, the template memo is used, and the page shows the rejected draft and the reason. The limit: it does not read every way of writing a figure, and a real figure in the wrong place passes.
- **Approval needs a clean request and a name.** It is refused while findings are open. The limit: there is no sign-in, so the name is whatever was typed.

![The memo number check reporting a figure that was not computed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kube-paved-road-cli/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  C[kpr command] --> P[Request reader]
  A --> P
  M[Model, optional] --> P
  M --> O
  P --> G[Guardrails]
  G --> R[Cost and files]
  R --> O[Memo and number check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn, PyYAML |
| Page | One static HTML file with no build step |
| Command line | `kpr`, sharing the planning code with the web app |
| AI | Optional model behind a chat completions endpoint |
| Tests | pytest, ruff and an evaluation command |

## Run it

Needs Python 3.11 or later.

```bash
./run.sh setup
. .venv/bin/activate
./run.sh test
./run.sh eval
kpr scaffold --sample messy              # blocked, exit code 2
kpr scaffold --sample messy --fix -o out/
./run.sh serve                           # http://127.0.0.1:8041
```

To use a model, set `LLM_GATEWAY_URL` to the base address of a chat completions server that needs no key or model name. Without it the model button is off.

## Technical details

- **Files:** Deployment spread across zones, Service, ServiceAccount, HorizontalPodAutoscaler, PodDisruptionBudget and NetworkPolicy. A public service also gets an Ingress with a firewall placeholder. When the secrets field reads manager, an ExternalSecret is added.
- **Alerts:** error budget burn over three pairs of time windows.
- **Data:** approvals and the log live in memory and are lost on restart.
- **Request reader:** pattern based, so it can miss or misread a phrase.
- **Model errors:** a refused connection falls back to rules and the template. Some other failures end in a server error.
- **Evaluation:** written to catch regressions. It does not measure how well new phrasing is read.
- **Not included:** applying files to a cluster, real prices and more than one region.
