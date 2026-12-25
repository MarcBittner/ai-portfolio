# See which clusters a config change reaches

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cluster-layer-change-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A platform team runs many Kubernetes clusters from shared settings. One line can rebuild
production machines or quietly stop an alert from firing. This desk shows which clusters a
change reaches, what it does to each and where it is stopped, before it is applied.

**Live demo: [cluster-layer-change-desk-demo.tanglement.dev](https://cluster-layer-change-desk-demo.tanglement.dev)** (it answered "not found" when this page was written)

The fleet is invented. Nothing is applied to a real cloud.

![The blast radius of a change, stack by stack](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-layer-change-desk/docs/main.webp)

## Try it

1. Press **Bigger prod nodes**. The counts show 14 of 24 stacks touched, 14 node pools replaced and 2 that keep an override. The last two rows of the table name the cluster layer that pins them.
2. Press the stack name aws-use1-prod-a, then the tab `stack.tfvars.json`. The difference shows the machine type going from m6i.2xlarge to m6i.4xlarge.
3. Press **Approve and apply prod** (the button also shows the count). The 14 changed rows turn to "applied".
4. Press **Trim scrape jobs to save metrics cost**. 23 stacks are blocked because an alert would go blind, and the apply button for dev is disabled.
5. Under **Fleet today**, aws-apse1-prod-a already has a blind alert, DnsServfail, caused by its own cluster settings.

## What it does

| Part | What it does |
|---|---|
| Make a change | Four ready changes, or pick a layer, a key and a new value |
| Blast radius | Counts, then each stack with its plan, gate and reasons, applied in waves |
| Stack | Effective settings with their layer, and the generated files with differences |
| Fleet today | Each cluster's version, overrides and blind alerts |

For each cluster it generates Terraform variables, alert rules, a metrics collector config, a dashboard and a Spacelift stack entry.

## Why it is built this way

- **The later layer wins, and the winner is recorded.** The layers are global, cloud, environment, region and cluster. The config tab names the layer behind each value. The limit: the layers are fixed in code, and each plan starts from them, so an applied plan does not carry into the next one.
- **Losing a scrape job blocks the stack.** An alert whose metrics are no longer collected would be blind. The limit: a threshold raised so high that the alert cannot fire is not blocked.
- **A block comes from what the change alters.** The blind alert already on one cluster does not stop an unrelated change. It shows in the fleet table instead.
- **The server holds the wave order.** Changed environments go dev, staging, prod, and a direct call to apply a blocked wave is refused. A blocked prod stack does not stop dev or staging. Prod needs an approval flag, but there is no sign-in, so whoever holds the plan id can send it.

![A change blocked because alerts would go blind](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-layer-change-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> L[Five config layers] --> P[Plan and gates per stack]
  L --> F[Generated files and differences]
  P --> W[Waves held in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, PyYAML |
| Page | One static HTML file, no build step |
| Infrastructure | Terraform for GKE and EKS in `terraform/` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn layerdesk.app:app --port 8080
```

Or with a container:

```bash
docker build -t cluster-layer-change-desk .
docker run -p 8080:8080 cluster-layer-change-desk
```

## Technical details

- **The plan preview is computed from the layers.** It does not run Terraform, call a cloud or call Spacelift.
- **Block rules:** a removed scrape job, a node minimum above the maximum, a version downgrade or a skipped minor version, a prod network policy other than default-deny, and a prod minimum under three nodes. Each applies when the change touches that setting.
- **Replacement:** a change of node size or disk size is shown as replacing the node pool.
- **Privacy:** the app asks for no personal data.
- **Data:** the newest 200 plans are held in memory, so a restart drops them.
- **Terraform:** the definitions in `terraform/` are what the variables feed. The app does not run them.
- **Not included:** sign-in, stored history and machines outside the clusters.
