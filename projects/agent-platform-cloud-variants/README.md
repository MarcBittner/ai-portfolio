# Agent Platform Cloud Variants

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-cloud-variants-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?logo=kubernetes&logoColor=white)](https://kubernetes.io/)

A team that runs AI agents inside its customers' clouds needs the same guarantees on each cloud:
machines that cannot be reached from the internet, no stored keys that could leak, and software
versions that cannot change unnoticed. This project describes that platform for four clouds, and a gate reads the files and says which guarantee a change would remove.

**Live demo: [agent-cloud-variants-demo.tanglement.dev](https://agent-cloud-variants-demo.tanglement.dev)**

The customers, changes and orders are invented. The page does not touch a cloud account.

![The requirement table for four clouds](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-cloud-variants/docs/main.webp)

## Try it

1. Read the table under **1. Does every cloud provide the same platform?** Thirteen requirements are checked for four clouds, and each cell says "pass". Press a cloud's name below it to read its files.
2. Keep the first change in the list, a public address for the cluster API, and press **Run the gate**. It is blocked, with the lost requirement and the changed lines.
3. Choose the change that ends in **Give agent nodes more memory** and press **Run the gate** again. It is allowed.
4. Press **Generate**. You get a Terraform variables file and a Flux file for the example customer. Change the network to `10.0.0.0/16` and press it again: refused, because it overlaps the service range.
5. Press **Kill the worker after it writes the order**: one order. Untick **idempotency keys** and press again: the customer is ordered twice.

## What it does

| Part | What it does |
|---|---|
| Requirement matrix | Checks Oracle Cloud, Azure, AWS and GCP files against one contract |
| Change review | Applies one of seven prepared changes to the files in memory and runs the contract on the result |
| Onboard a customer | Turns a name, cloud, region, size and network into two files and a list of pipeline steps |
| Kill an agent worker | Plays a scripted four-step run with a crash after the order is written |

## Why it is built this way

- **The verdict comes from the files.** The checks parse the Terraform and Kubernetes files on each request, so an edited file changes the table. Limit: they read the text and do not ask a cloud what is running.
- **Each prepared bad change is blocked for its own reason.** Six of the seven break one requirement each, and the seventh is harmless and passes. Limit: most checks ask whether one matching resource is right. A second, public cluster added beside the private one still passes.
- **All clouds share the same inputs and outputs.** The contract compares variable and output names, so the same variables file shape fits each cloud. Limit: Oracle Cloud and GCP need extra inputs, which the generated file lists as comments.
- **A crash does not write the order twice.** The order is stored under a key made from the run and step, so the second worker finds it and skips. Limit: this is a simulation in memory, and with the keys off the order is doubled.

![The worker crash with the resumed run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-cloud-variants/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  T[terraform: one folder per cloud] --> C[Contract checks]
  K[k8s: base and overlays] --> C
  A --> C
  A --> R[Prepared changes] --> C
  A --> O[Onboarding files]
  A --> W[Scripted agent run]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, FastAPI, Pydantic, Uvicorn |
| Infrastructure | Terraform modules for OCI, Azure, AWS and GCP |
| Workloads | Kubernetes manifests with Kustomize overlays, written for Flux |
| Parsing | `python-hcl2` and `pyyaml` |
| Page | One static HTML file, no build step |
| Tests | pytest and httpx |

## Run it

Needs Python 3.11 or newer. No cloud account is needed.

```bash
cd projects/agent-platform-cloud-variants
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/uvicorn variants.api:app --port 8080
```

## Technical details

- **Differences between clouds:** agent pods get their identity through an identity policy on OCI, a federated identity on Azure, Pod Identity on AWS and Workload Identity on GCP. The OCI overlay also installs Calico, because the network policy needs an engine there.
- **Files:** `terraform/` has one module per cloud. `k8s/base` holds the worker, its disruption budget, autoscaler and network policy; `k8s/overlays` holds what differs.
- **Input rules:** a customer name has 3 to 18 characters, and the network must be a private IPv4 range of /16 or larger.
- **CI:** `ci.sh` runs `terraform validate` and a Kustomize build for each cloud. The modules have not been applied to a real account by this project.
- **Data and privacy:** the app stores nothing. Each request is computed from the files and the inputs.
- **Limits:** the agent's plan is scripted and no model is called. The image address is a placeholder. The network policy allows port 443 to any address. On AWS the node group has bounds, but no autoscaler is installed.
- **Tests:** the shipped files on four clouds, the seven changes, a missing output, onboarding input and the crash.
