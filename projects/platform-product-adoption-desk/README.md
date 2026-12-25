# Platform product adoption desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-product-adoption-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A platform team's work counts once product teams use it. This app treats the platform as a
product with six product teams as customers: it rolls a change out in waves, reads what each
team says back and checks a request list against a quarter.

**Live demo: [platform-product-adoption-desk.demo.tanglement.ai](https://platform-product-adoption-desk.demo.tanglement.ai)**

All clusters, teams, replies and requests are invented. It reworks the
[platform change adoption desk](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/platform-change-adoption-desk)
for product teams on a supply chain system.

![The rollout waves with the health gate stopped on a failing cluster](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-product-adoption-desk/docs/main.webp)

## Try it

1. Keep "Replace static cloud keys with workload identity" selected. Press **Start the canary wave**, then **Run the next wave**. The health gate halts on a cluster with too many errors and holds the later waves.
2. Press **Reset**, then **Read the replies**. Each team's reply gets a label.
3. One team says "All set" while the scan shows its clusters are not. Press **Approve these labels and replan** and those clusters stay held.
4. Press **Draft for product teams** to get an announcement built from the plan.
5. Press **Triage the queue**.

## What it does

The app is one page with five numbered parts.

| Part | What it does |
|---|---|
| Roll it out in waves | Canary, then dev and staging, production, tier 0 and after the freeze, with held clusters and reasons |
| Read what the teams said back | Editable replies, a label for each, and your own choice before approving |
| Report adoption | An adoption note for product teams or for leadership |
| Roadmap intake | Sorts a fixed list of requests and marks which security and roadmap items fit the quarter |
| Checks | Safety cases run by the code, and how the keyword reader scores |

## How the AI is kept honest

- **A reply cannot schedule a cluster the scan blocks.** The planner tests the scan result before it looks at any label. The limit: the scan is a set of fields in invented data, not a probe of a cluster.
- **You approve labels before they move the plan.** On the page, reading replies only fills the choices; the plan changes when you press the approve button. The server itself accepts labels from any caller.
- **The model's paragraph is filtered.** Code checks it for digits, some number and date words, cluster names and phrases such as "commerce team", and keeps a failing paragraph out of the note. The limit: the check misses some spellings and bare team names, and a rejected draft can still be opened under the note.
- **A disputed request follows the keywords.** In the intake queue, when the model returns an allowed label that differs from the keyword label, the keyword label decides and the row is marked. The limit: a row is marked only when the two differ, so a wrong label they share passes.
- **With no gateway set, the page says so.** With the model box ticked, it shows the reason and uses keyword labels or the facts written by code. The limit: some bad gateway addresses or replies end in a request error.

![The replies with their labels beside the plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-product-adoption-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[FastAPI routes]
  A --> W[Wave planner and error gate]
  A --> R[Reply and request labels]
  A --> N[Announcement]
  D[Invented fleet and replies] --> W
  R -.optional.-> G[Model gateway]
  N -.optional.-> G
  A --> M[Metrics endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Storage | No database |
| Infrastructure files | Terraform modules for EKS, GKE and AKS, and a Grafana dashboard |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m adoptdesk.evaluate
pytest
uvicorn adoptdesk.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it, keyword labels and code-written facts are used.

## Technical details

- **Gate.** A cluster over 1% errors stops later waves. The error rates are scripted in the data, and the Kubernetes upgrade has none, so it never halts.
- **Privacy.** With a gateway set and the model box ticked, reply texts, a wording of the change title and the request list go to it, along with a visitor value.
- **Metrics.** `/metrics` returns Prometheus text for the starting plan. It does not follow clicks on the page. The dashboard file is `deploy/grafana/dashboard.json`.
- **Terraform.** `deploy/terraform/` holds cluster modules for the three clouds, with a canary cluster for each. The app does not run them.
- **Checks.** The evaluate command exits with an error if a safety case fails. The keyword scores cover a dozen phrases and say nothing about the model.
- **Not included.** No connection to a cloud account, no sign-in and no saved state.
