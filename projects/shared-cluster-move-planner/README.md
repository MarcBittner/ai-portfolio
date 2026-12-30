# Moving one machine per customer onto a shared cluster

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-cluster-move-planner.demo.tanglement.ai)

A platform team that runs one virtual machine per customer wants them all on one shared
Kubernetes cluster. This demo takes a list of installs and returns the node count, the
monthly cost before and after, the order of the move and Terraform for each tenant.

**Live demo: [shared-cluster-move-planner.demo.tanglement.ai](https://shared-cluster-move-planner.demo.tanglement.ai)**

The installs and prices are made up and no cloud is touched.

## What it does

| Part | How |
|---|---|
| Sizing | Request = p95 use plus headroom; 1 vCPU and 4 GiB of each node are held back |
| Placing | First-fit decreasing, regulated installs in their own pool |
| Failure check | With no spare node, packs again on one node fewer |
| Waves | One small install first, then by class and size, limited by count and copy window |
| Terraform | Node groups, and per tenant a namespace, quota and network policy |

Limits: the plan looks at CPU, memory and copy time only, not disk throughput or licences.
The Terraform is a starting point and has not been applied to a cloud account. A network
policy works only with a network plugin that enforces it.

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/shared-cluster-move-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn clustermove.api:app
```
