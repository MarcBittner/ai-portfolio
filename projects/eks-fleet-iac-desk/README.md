# EKS Fleet and IaC Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eks-fleet-iac-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Whoever is on call for a company's cloud platform needs to spot trouble before it happens.
This app reads a description of server clusters, cloud accounts and a planned infrastructure
change. It lists the risks and says which parts the change touches.

**Live demo: [eks-fleet-iac-desk.demo.tanglement.ai](https://eks-fleet-iac-desk.demo.tanglement.ai)**

The company in the examples is invented, and the app does not connect to a cloud.

![The cluster findings listed by severity](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eks-fleet-iac-desk/docs/main.webp)

## Try it

1. The page opens on **1 · EKS fleet**. Press **Check**. You see 12 findings, all on the cluster eks-prod-us-east-1, with the high ones first.
2. Press **2 · AWS accounts**. It runs at once and lists 8 findings, such as two network ranges that overlap.
3. Press **3 · Terragrunt change**, choose **Bump the EKS module (shared by 3 units)** and press **Check**. Three units are listed in order, with a note to apply one environment first.
4. Choose **Change the prod VPC (database depends on it)** and press **Check**. The database unit is under "Apply by a human".
5. Choose **Docs only** and press **Check**. All units are skipped. To try your own case, open **Input JSON (edit it)**, edit and check again.

## Screens

| Screen | What it does |
|---|---|
| 1 · EKS fleet | Checks Karpenter node pools, Cilium and ArgoCD apps for each cluster |
| 2 · AWS accounts | Checks network ranges, links between accounts, role trust and account policies |
| 3 · Terragrunt change | Turns a list of changed files into a plan order, an apply list and notes |

## Why it is built this way

- **The findings come from fixed rules.** No model is called: `fleet.py` and `org.py` compare fields in the input with set conditions, so the same input gives the same list. The limit: a fleet rule meant for production applies only when `env` is exactly "prod".
- **A network link is flagged when a side lists no routes.** The check looks at `routes_a` and `routes_b` on each link. The limit: it does not check that the listed routes point anywhere useful, and a path through a third account does not count as a link.
- **A unit marked stateful is left off the automatic apply list.** It goes under "Apply by a human", provided unit paths are unique. The limit: a unit that depends on it and is not marked stays on the automatic list, and the app applies nothing itself.

![The plan for a change to the production network](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eks-fleet-iac-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[samples.py] --> A
  A --> F[fleet.py rules]
  A --> O[org.py rules]
  A --> I[iac.py planner]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Network maths | `ipaddress` from the standard library |
| Page | One static HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/eks-fleet-iac-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m fleetdesk   # http://127.0.0.1:8080
```

Set `PORT` to use another port.

## Technical details

- **Data:** the sample clusters, accounts and repository are written in `samples.py`.
- **Fleet rules:** they cover CPU limits, spot capacity, disruption budgets, instance families, Cilium version, default-deny, Hubble, drift, pruning and moving branches.
- **Account rules:** a role marked `third_party` that trusts an `account:` value needs an ExternalId. An account marked as having no service control policy is reported, if account ids are unique.
- **Plan notes:** A locked state is mentioned for a unit the change affects.
- **Skipped share:** the percentage on screen 3 counts units the change does not touch. It is not a measure of CI time.
- **Errors:** input that is not valid JSON is reported on the page. The server answers many wrong shapes with a 422 message, though not all, and gives a 413 for very large data.
- **Privacy:** there is no sign-in, and the app does not store what you send.
- **API:** `POST /api/fleet`, `POST /api/org` and `POST /api/iac` take the page's JSON wrapped as `data`, and the last also takes `changed`.
- **Tests:** they cover the three rule sets and parts of the API.
- **Not included:** a live cloud account, reading real Terraform or Kubernetes files, and running a plan or apply.
