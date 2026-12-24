# Hybrid network apply order

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hybrid-network-apply-order-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A network change across AWS, Azure and a datacentre can be right when it is finished and still cut people off on the way there. This app reads the Terraform plans, follows the traffic that must survive, and finds the order of steps that loses the least. When a step fails, it says whether to stop, retry or go back.

**Live demo: [hybrid-network-apply-order-demo.tanglement.dev](https://hybrid-network-apply-order-demo.tanglement.dev)**

The network, the traffic and every address are invented.

![Steps against traffic, with the reply lost at the datacentre firewall](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hybrid-network-apply-order/docs/screenshot.png)

## Try it

1. The page opens on **No order of these steps avoids an outage.** One workspace at a time costs 14 minutes, the best order 7. The drawing shows why: the request takes the new tunnel, the reply comes back through a firewall that never saw the connection open.
2. Press **Start the run**, then **Mark all steps before the window as done**, then **Done** twice, then **This step failed**. The app says **Go back now** and lists three steps to undo, in order.
3. Press **We went back: end the run**, then **Use the smallest fix**. Two edits bring the outage to 0 minutes: the route is written as two halves, and the firewall skips its state check during the move.
4. Press **Load the plan Terraform made after this edit**. The headline stays **This order drops nothing.**
5. Press **Reset sample data**, then **Add traffic**. The headline becomes **Do not start**: the plans remove the rule this traffic needs.

## What it does

| Part | What it does |
|---|---|
| Steps against traffic | Shows each kind of traffic after every step, the maintenance window, and where it is unsafe to stop |
| Path | Draws request and reply, names the resource that drops the traffic, and lists every hop |
| What would make it better | Solves every combination of the offered edits and shows the minutes each one leaves |
| Run | Marks steps done or failed, and works out the way back |
| Your order | The arrows move a step, and the app scores your order or says why it cannot be run |
| Download runbook | A Markdown change record with commands, tests and an undo for each step |
| Use your own plans | Takes `terraform show -json` files and a `site.yaml` for the datacentre, tunnels, traffic and timing |

## Why it is built this way

- **Both directions are followed.** A stateful firewall drops TCP when it sees only half of a connection. A check of the finished design cannot find this, because it exists only between two steps.
- **The gap inside a step counts.** Terraform deletes a transit gateway route before making it again. The app reads that from the plan and counts the minute in which neither route exists.
- **The order is searched, not guessed.** The solver goes through the reachable states and minimises the outage, first for traffic that allows none. A test compares its answer with 400 random legal orders.
- **What it cannot see is listed.** Unknown resource types, missing security groups and ids known only after apply appear under **Not checked**.
- **Steps with no way back come late.** Deleting an AWS VPN connection loses its addresses and keys, so it is marked and left until nothing else depends on it.

![The way back after a failed step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hybrid-network-apply-order/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser strips secrets] -->|plans and site.yaml| A[FastAPI]
  A --> P[plan.py: resources and what comes first]
  P --> F[facts.py: routes, tunnels, rules]
  F --> M[model.py: follow traffic in any state]
  M --> O[order.py: best order and way back]
  O --> R[report.py: page data and runbook]
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Engine and API | Python 3.11, FastAPI, PyYAML |
| Page | HTML, CSS and JavaScript without a build step |
| Sample plans | Made by Terraform 1.9.8 with the AWS and Azure providers |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn applyorder.main:app --port 8080
```

## Technical details

- **Privacy:** nothing is stored or logged from a plan. A reload returns to the sample. Before sending, it drops sensitive values, variable defaults and most constants.
- **Resources read:** AWS VPC route tables, transit gateway routes, associations and propagations, VPN connections, security groups and network ACLs. Azure virtual networks, route tables, network security groups, VPN gateways, connections and local network gateways.
- **Sample:** `terraform/make_plans.py` plans the files in `terraform/` against an invented state. No cloud account is used.
- **Minutes are estimates** from `site.yaml`.
- **Limits:** at most 12 steps may affect one kind of traffic, 40 kinds of traffic and 8 MB of input. When two Azure connections claim the same range, the app assumes either may be used.
- **Not included:** BGP, NAT, DNS changes, peering, third-party appliances and Azure Firewall. It follows new connections, so long-lived sessions need their own check. Only listed traffic is checked.
- **Tests:** the sample's outage minutes were worked out by hand first and are written at the top of `tests/test_sample_change.py`. Others cover rule order, reply ports, modules, bad input and simultaneous visitors.
