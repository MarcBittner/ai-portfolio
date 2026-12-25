# Self-service database platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://selfserve-stateful-db-platform.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that need a database often wait on a platform team, and a quick request can
hide a risky setup. This app reads a plain-English request, checks it against
platform rules, writes the deployment files and rehearses the rollout.

**Live demo: [selfserve-stateful-db-platform.demo.tanglement.ai](https://selfserve-stateful-db-platform.demo.tanglement.ai)**

All teams, requests and latencies are invented, and the rollout is simulated.

![A request turned into fields, a verdict and deployment files](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfserve-stateful-db-platform/docs/main.webp)

## Try it

1. The page opens with a production request filled in. Press **Propose a cluster**. A table shows each field and whether it came from your words, the model or a default. Below it are the verdict, a monthly estimate and three files.
2. Type a name in **approver name (prod)** and press **Approve and roll out**. You see replicas replaced one at a time and a chart of p99 latency against its limit.
3. Under **Inject**, choose `new values set a 6 GiB memory limit` and roll out again. The first replica is killed for running out of memory and the rollout rolls back. **Explain to the team (model)** puts the cause in plain words.
4. Press **2. A risky ask**, then **Propose a cluster**. The plan is blocked: open to the internet, one copy in production, too little capacity. **Apply the suggested fixes** produces an allowed plan.
5. Press **Run the eval** to see how often the rule-based reader gets a field right, with its misses.

## What it does

| Part of the page | What it does |
|---|---|
| Ask | Takes a request in your own words, with three samples |
| What was understood | Lists each field, its value and where it came from |
| Guardrails and plan | Blocks or allows, estimates cost, renders Terraform variables, Helm values and an Argo CD application |
| Approve and roll out | Replaces one replica at a time under generated load |
| Why it stopped | Names a known cause with its evidence, or says the cause is unknown |
| How good is the reader? | Scores the rule reader on hand-written requests |

## Why it is built this way

- **A field the rule reader finds in your words beats the model.** The model only fills fields the reader did not find, and a public exposure suggested by the model is ignored. Limit: the reader is a set of patterns and can misread a phrase, so check the table before you approve.
- **Code gives the verdict, not the model.** Public exposure, fewer than three production replicas and too little capacity are blocked by ordinary functions. Limit: capacity and prices are round planning figures.
- **An approval is tied to the files you reviewed.** The apply call carries a hash of the three files and is refused if the files would now differ. Production also needs an approver name. Limit: the name is typed text and is not checked against any login.
- **An explanation is checked before it is shown.** A model explanation that is over 600 characters, or has a run of digits not found in the facts, is replaced with fixed text. Limit: a new number built from known runs, or wrong words, can get through.

![A rollout halted and rolled back, with the cause and evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfserve-stateful-db-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  R[Request text] --> P[Rule reader]
  R --> M[Model through a gateway]
  P --> S[Merge into a spec]
  M --> S
  S --> C[Guardrails and cost]
  C --> F[Terraform, Helm, Argo CD files]
  F --> A[Approval]
  A --> O[Simulated rollout with p99 gate]
  O --> D[Cause and explanation]
```

## Stack

| Part | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Page | One static HTML page with a small script |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL`, optional |
| Infrastructure files | Helm chart in `deploy/chart`, Terraform module for AWS in `deploy/terraform` |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. Without `LLM_GATEWAY_URL` the app runs on the rules alone and says so.

```bash
cd projects/selfserve-stateful-db-platform
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q && python -m dbplatform.evaluate
uvicorn dbplatform.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data:** the samples and the eval requests are written by hand and invented. The audit trail keeps the latest 50 entries in memory and is lost on restart.
- **Privacy:** when a gateway is set, your request text is sent to it, along with a visitor address for its limits. Do not type real data into the demo.
- **Rollout:** latency comes from a simple queue formula with injected penalties. It is not a benchmark and no cluster is touched.
- **Limits:** the Terraform module is for AWS. For GCP and Azure the app writes variables and Helm values, with no module. The Helm chart refuses to render a public service.
- **Tests:** they cover the reader and merge, the rules, the rollout and the API gates. The eval scores the offline reader only, not the model.
- **Not included:** a live cluster, remote state, secrets management, backup jobs or resharding.
