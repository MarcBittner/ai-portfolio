# PHI Cluster Savings Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://phi-cluster-savings-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Cost tools tell a platform team what to cut from its Kubernetes cluster. Some of those cuts save nothing, and some
quietly use up the spare room that keeps patient-facing services alive when a data center zone fails. This page tests
the proposed cuts together, says ship or hold, and finds the set worth doing this week.

**Live demo: [phi-cluster-savings-gate-demo.tanglement.dev](https://phi-cluster-savings-gate-demo.tanglement.dev)**

The cluster, workloads, usage and prices are invented.

![Four cost cuts on hold because together they fail the loss of a zone](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-cluster-savings-gate/docs/screenshot.png)

## Try it

1. The page opens on **HOLD**. None of the four ticked changes fails alone. Together they fail the loss of zone us-east-1b, and the map shows what is left.
2. Press **Find the best safe set**. It turns to **SHIP** with three changes and $6,589 a month. Each change says why it is in or out.
3. Press **Halve the CPU request of eligibility-api**. It has the largest claim, $2,770, and saves $0: the autoscaler answers with twice the pods. Press **Apply suggested repair**. It now saves $2,943.
4. Set **Engineer-days this week** to 7 and press **Find the best safe set** again. Five changes pass and save $11,106. The repaired one is what makes the rest safe.
5. Press **Download kustomization.yaml** for the patches. It expects your export beside it as `cluster.yaml`. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Verdict | Ship, hold or nothing to ship, with the reason, the claimed saving and the real one |
| Proposed this week | Every change checked alone, and its part in the best set |
| Cluster map | The nodes that remain, and a drill for each zone and for Spot |
| Change detail | The arithmetic, a suggested repair and the patch, which you can edit and check |
| Use your own cluster | Your `kubectl` export, usage and prices, with **Draft changes from usage** |

## Why it is built this way

- **Money is counted in nodes.** Smaller requests do not lower the bill until a node can leave. The engine schedules the pods, removes the nodes that can be drained, and subtracts what a spending commitment already covers. Limit: it prices one busy hour, not a day.
- **A change is a real patch.** It is merged into the manifests and the cluster is worked out again, so autoscalers, disruption budgets, taints and spread rules have their say. Limit: it tests the end state, not the rollout.
- **Safe means surviving a lost zone.** Each zone is taken away with no new capacity. A critical workload must keep the pods its disruption budget asks for, even if its pods are placed last. Limit: only workloads that carry your critical label count.
- **PHI rules are hard stops.** PHI must stay in the service mesh, where traffic is encrypted (45 CFR 164.312(e)(1)), and on nodes set aside for it. Limit: it knows Istio sidecars only, and trusts your PHI label.
- **Savings do not add up.** One change with a claim of $0 adds over $3,000, and two good ones can break each other. So the combinations that fit the days are priced, and the largest saving that passes wins. Limit: 10 changes at a time.

![The best safe set after the repair, with the reason for each change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/phi-cluster-savings-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Manifests, usage, prices] --> M[Model]
  C[Proposed patches] --> A[Merge patches] --> M
  subgraph Browser tab
    M --> S[Schedule and drain nodes] --> L[Lose each zone and Spot] --> R[PHI, memory and CPU rules] --> V[Ship or hold]
    S --> B[Bill after commitment] --> V
  end
  W[FastAPI] -->|built files| M
```

## Stack

| Layer | Choice |
|---|---|
| Engine and page | TypeScript, React 18, Vite, `yaml` |
| Server | Python 3.11, FastAPI: the built files and `/health` |
| Tests | Vitest, pytest, and a replay on a real Kubernetes scheduler |

## Run it

Needs Docker.

```sh
docker build -t phi-cluster-savings-gate .
docker run -p 8080:8080 phi-cluster-savings-gate
```

## Technical details

- **Privacy:** files you paste or open are read in the tab. The page's security policy blocks scripts from sending data, and the server has no route that accepts it.
- **Tests:** the expected numbers were worked out by hand, with the arithmetic beside each one in `web/src/engine/engine.test.ts`.
- **Checked against Kubernetes:** `tests/real_scheduler.py` replays the sample on a real API server and scheduler. On version 1.33, no critical workload in the 23 replays ended with fewer pods than the engine warned of, and each of the 3 reported shortfalls happened. It needs the Kubernetes binaries, so it is not part of CI.
- **Pricing:** one busy hour, for 730 hours a month.
- **Limits:** 40 nodes and 800 pods. Nodes are removed or added, never swapped for another size. Disks are assumed to be spread evenly over the zones. Memory autoscaling, soft affinity and rules inside namespaces other than the pod's own are not modelled.
- **Not included:** sign-in, a connection to a live cluster or bill, and applying the patches. It is not a HIPAA audit: it checks two safeguards that cost cuts tend to break.
- **No language model.** Every figure and sentence comes from code.
