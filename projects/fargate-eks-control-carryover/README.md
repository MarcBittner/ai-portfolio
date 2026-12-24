# Will this service keep its authorization when it moves from Fargate to EKS?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fargate-eks-control-carryover-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A government system may only run while its security controls hold. Fargate quietly meets several of them. Move the service to Kubernetes and they are gone, with no line in the change that says so. This app reads the files of both sides, names the NIST 800-53 controls that were lost, and helps to repair them. It is for the engineer who owns the move and has to show the proof.

**Live demo: [fargate-eks-control-carryover-demo.tanglement.dev](https://fargate-eks-control-carryover-demo.tanglement.dev)**

The service, account and network in the sample are invented.

![The verdict and the controls lost in the move](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fargate-eks-control-carryover/docs/screenshot.png)

## Try it

1. Read the verdict: **Do not cut over**. 6 of 16 controls are not met, 3 connections would fail and 2 answers are not in the files. Open **Only the load balancer can connect**: the NetworkPolicy exists, but no setting turns enforcement on.
2. Press **Give the pod the task's security group**. The network controls hold again, and two new failures appear: **Cluster DNS** and **Health probe**.
3. Press **Allow cluster DNS**, then **Run the probe inside the container**. Both connections read **Works**.
4. Press **Apply the other** 7 fixes. The verdict turns to **Needs a signature**: no file shows who patches the nodes, so that stays an open item. Press **Write the change record** for a draft impact analysis.
5. Press **Reset sample data**, then **Copy the rules into a NetworkPolicy**. This route fails in other places: the database refuses the pod, and S3 cannot be named in a policy.

## What it does

| Part | What it does |
|---|---|
| Controls | One row per requirement, with the deciding lines on Fargate and on EKS |
| Will it still run? | Follows each connection through security groups, NetworkPolicy and VPC endpoints |
| Check your own service | Paste or open a task definition, Terraform and manifests, and run the same checks |
| Change record | Impact analysis with file hashes, plan sentences, open items with due dates, and commands for live proof |

## Why it is built this way

- **A policy only counts when something enforces it.** A NetworkPolicy is ignored until the VPC CNI add-on sets `enableNetworkPolicy`, or a Calico or Cilium agent is in the manifests. Other engines are not recognised.
- **Security and running are checked together.** A fix can close a control and cut the app off from DNS. After each fix, both lists are worked out again from the edited files. This is a reading of the rules, not a test on a live network.
- **Unclear is an answer.** When the files do not settle a question, the row says "Not shown in the files" and counts as open. A missing setting is not read as a yes. The limit: only the listed controls are asked.
- **Fixes edit your text, not a copy of it.** They change the few lines they need and keep the rest in place. The add-on's `configuration_values` are the exception: they are rewritten as one line. If a safe edit is not possible, the app says so and leaves the file alone.

![The security group route: the network controls hold again, DNS and the health probe break](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fargate-eks-control-carryover/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: files, undo history] -->|three files| A[FastAPI]
  A --> P[parse.py: values with line numbers]
  P --> N[net.py: who can reach whom]
  N --> C[controls.py and connections.py]
  C --> F[fixes.py: edit the text, check again]
  C --> R[record.py: change record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, uvicorn |
| Readers | `python-hcl2` for Terraform, `PyYAML` for manifests and the task definition |
| Screen | HTML, CSS and JavaScript without a build step |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/fargate-eks-control-carryover
pip install -e ".[dev]"
pytest -q
uvicorn carryover.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores no files. Your text stays in the browser tab and is sent with each check. Remove account numbers and secrets before you paste.
- **Read as text:** Terraform is not planned or applied. Resource blocks, simple variables and locals are followed. Modules, loops and functions are not expanded, so what they create counts as missing.
- **Scope:** one Fargate service against one Deployment, StatefulSet or DaemonSet. Only the first cluster and node group in the file are read.
- **Network model:** security groups for pods are read in strict mode. IPv4 only. Route tables, network ACLs and the DNS names of FIPS endpoints are not checked.
- **Risk and due dates:** the risk levels are the author's proposal. Due dates are 30, 90 and 180 days for high, moderate and low.
- **Limits:** 80,000 characters per file and 200 operators per Terraform expression. YAML aliases are refused. Files are checked one visitor at a time.
- **Tests:** the sample's answers were worked out by hand. The tests then make one edit at a time and check both routes, each offered fix and broken input.
- **Not included:** a connection to AWS or a cluster, a full 800-53 baseline, sign-in. The record is a draft; a person decides.
