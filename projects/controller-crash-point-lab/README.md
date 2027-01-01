# Controller crash-point lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://controller-crash-point-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.26](https://img.shields.io/badge/Go-1.26-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![controller-runtime](https://img.shields.io/badge/controller--runtime-326CE5?logo=kubernetes&logoColor=white)](https://github.com/kubernetes-sigs/controller-runtime)

A provider rents out physical servers as Kubernetes clusters, one customer after the other. If the
program that moves the servers dies or freezes halfway, a new customer's machine can be wiped. This lab
breaks that program at each write and shows which builds harm a customer.

**Live demo: [controller-crash-point-lab-demo.tanglement.dev](https://controller-crash-point-lab-demo.tanglement.dev)**

Customers, servers and orders are invented, and the hardware is simulated. The controller is real Go code.

![The verdict, the guards and the grid of writes and faults](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/controller-crash-point-lab/docs/screenshot.png)

## Try it

1. The page opens on a build with leader election and no fence: 116 of 656 disturbed runs harm a customer. Press **Show the worst run**. A frozen leader wakes up and wipes m01, which now belongs to the next customer.
2. Press the blue **Turn on:** button, which names the guard **Fence hardware by leader term**. The grid runs again and 12 bad runs are left, in the **Old cache** column.
3. Press **Show the worst run** again, then **Turn on:** for **Read the claim live before a wipe**. The verdict turns green.
4. Press **Show how it recovers** to see the gateway refuse the old leader.
5. Open **Edit the manifests**, change an order or a server, and press **Run these manifests**. **Reset sample data** brings the first view back.

## What it does

| Part | What it does |
|---|---|
| The change | Three sample changes, or your own `TenantCluster` and `Machine` manifests |
| Guards in this build | Four design choices of the controller, each with what it is worth in this change |
| Every write, every fault | One row for each write, one column for each of five faults |
| Story of a run | The steps of both controllers, the true state of each server, the harm, and the guard that stops it |

## Why it is built this way

- **A lease does not stop an old leader.** A process that froze before a command still sends it when it wakes, whatever it checked before. So each hardware command carries the lease's `leaseTransitions`, and the gateway refuses an older term. The limit: real management interfaces do not check a term, so a gateway has to stand in front of them.
- **The API server guards its own objects, not the hardware.** `resourceVersion` refuses a write based on an old read. A wipe has no such check, so the claim is read past the cache first. The limit: this costs one more API read for each server on each release pass.
- **The controller is ordinary, the disturbance is outside it.** The same reconciler runs in the lab and, in a test, under a controller-runtime manager with leader election. The limit: the lab works the queue in rounds, one cluster at a time.
- **The in-memory API is held against a real one.** A test repeats 1,319 runs on a kube-apiserver with etcd and compares each cell. The limit: it uses a three-server change, not the page's samples.
- **Harm is judged on the true state.** The checks read claims and servers directly, not the controller's status. The limit: one fault in each run. Two faults together are not tried.

![All guards on: the gateway refuses the old leader's wipe](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/controller-crash-point-lab/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> W[internal/web]
  W --> L[internal/lab: faults and harm checks]
  W --> S[internal/scenario: manifests against the CRDs]
  L --> C[internal/controller: reconciler]
  C -->|through the lab| K[(Kubernetes API, in memory)]
  C -->|through the lab| G[internal/metal: hardware gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Controller | Go 1.26, controller-runtime, two CustomResourceDefinitions with CEL rules |
| API in the lab | The in-memory client of controller-runtime |
| Page | HTML, CSS and JavaScript, served by the Go program |
| Tests | Go tests, and envtest with a real kube-apiserver and etcd |
| Container | Docker, one static program |

## Run it

Needs Go 1.26 or newer.

```bash
cd projects/controller-crash-point-lab
go test ./...
go run ./cmd/crashlab -scenario handover -off fence
go run ./cmd/server
```

Then open http://localhost:8080. The `crashlab` line ends with exit code 1 when a customer is harmed, so it can gate a pipeline. Tests that need a real API server are skipped unless `KUBEBUILDER_ASSETS` names a folder with its programs; `ci.sh` fetches them.

## Technical details

- **Privacy:** there is no sign-in and no database. Finished grids stay in memory, at most 40, until others replace them. Do not paste real customer names.
- **Size:** at most 8 Machines and 3 TenantClusters in a change, and one grid at a time on the shared demo, so visitors may wait.
- **Hand-worked tests:** `internal/lab/hand_test.go` holds a one-server change whose ten writes and harmful cells were worked out on paper.
- **Random changes:** `internal/lab/random_test.go` tries 40 small random changes with all guards on and expects no harm. Not a proof.
- **Old cache:** modelled as its worst case, a cache that stopped when the change began, for one round.
- **Assumption:** the gateway learns of a new term before the new leader sends its first command.
- **Left out:** draining workloads, etcd membership, network details and version upgrades.
- **At ten times the size:** the grid grows with the square of the writes, so runs would be sampled.
