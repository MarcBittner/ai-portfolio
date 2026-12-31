# gpu-cluster-handover-desk

Live demo: https://gpu-cluster-handover-desk.demo.tanglement.ai

Taking over a rented GPU cluster. Enter a storage read number per node and an all-reduce bandwidth per node pair; the desk says whether a switch's uplinks, a node or its storage is at fault, which waiting jobs can still start whole, and drafts the note to the provider.

A demo: the sample nodes, numbers, jobs, floors and prices are made up. Nothing entered is stored.

## Rules it uses

| Finding | Rule |
|---|---|
| Bad node | more than half of its paths inside its own switch are slow (all its paths, if fewer than two are inside) |
| Switch uplinks | at least 80 % of the paths from that switch to other switches are slow, bad nodes left out |
| Slow storage | read below the floor |
| Job placement | all nodes or none, highest priority first, one switch first, never over a slow or unmeasured path (greedy, so it can miss a fit) |

Single-node checks (GPUs, NVLink, PCIe, ECC) are a different job: see [gpu-node-acceptance](../gpu-node-acceptance).

## Run

```sh
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn handover.api:app --port 8080
.venv/bin/pytest -q
```

Python 3.11, FastAPI, one static page.
