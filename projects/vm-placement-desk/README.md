# VM placement desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vm-placement-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![gRPC](https://img.shields.io/badge/gRPC-244c5a?logo=grpc&logoColor=white)](https://grpc.io/)
[![QEMU](https://img.shields.io/badge/QEMU-FF6600?logo=qemu&logoColor=white)](https://www.qemu.org/)

Teams that run a compute cloud have to decide which physical host each virtual machine
goes on, and have to move running machines off a host before it is repaired. This app shows
both: it explains each placement, plans a host drain, and live migrates a real QEMU guest.

**Live demo: [vm-placement-desk-demo.tanglement.dev](https://vm-placement-desk-demo.tanglement.dev)**

The hosts and virtual machines in the fleet are invented. The migration is real.

![A migration cancelled at its deadline, with the guest still running on the source](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vm-placement-desk/docs/migrate.webp)

## Try it

1. Under **Live migrate a running guest**, press **Write-heavy guest**. The state chips move to `copying-memory`, then `cancelling`, then `rolled-back`. The guest stays on the source and its counter keeps rising.
2. Press **Same guest, wider link**. The same memory load now reaches `completed`, and the summary shows how many milliseconds the guest was paused.
3. Press **Destination dies**. The copy breaks and the run ends `rolled-back`. Open **QMP transcript from both hosts** to read the commands and replies.
4. Under **Place a new VM**, press **Place it**. Each host is scored or shows why it was filtered out. Then press **Compare policies on 40 arriving VMs**.
5. Under **Drain a host for maintenance**, pick a host and press **Plan drain**. Each VM gets a destination and a wave.

The service runs one migration at a time on a small machine, so a run can take up to half a minute. If someone else's run is going, you see that one.

## Screens

| Screen | What it does |
|---|---|
| Live migrate | Boots a guest, copies it to a second QEMU process, shows states, memory left and QMP |
| Place a new VM | Filters and scores hosts under a chosen policy, renders libvirt domain XML |
| Policy comparison | Feeds the same arrivals to four policies and counts the large slots left |
| Drain a host | Orders the moves, books each on its destination, lists VMs with no destination |

## Why it is built this way

- **The migration is run by QEMU, not animated.** Each host agent starts its own `qemu-system-x86_64` and drives it over QMP with `migrate`, `query-migrate` and `migrate_cancel`. Both processes share one container, so this does not measure a network between hosts.
- **The state machine lists its legal moves.** `migrate.Transitions` names what may follow each state, and `Run.to` refuses other jumps. It lives in memory, so a restart forgets runs.
- **Success is checked on the guest, not on the reply.** The guest adds to a counter in its own memory. A run is `completed` when the destination's counter rises and the source is not running. The counter does not prove that the rest of memory arrived intact.
- **Failure leaves the guest where it was.** At the deadline, or if the destination process dies, the agent checks that the source is executing before reporting `rolled-back`. A source host failure is not covered.
- **Placement says no out loud.** Each rejected host carries one reason: state, CPU level, vCPU, memory or anti-affinity.

![Hosts scored or filtered out, with the reason, for one new VM](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vm-placement-desk/docs/placement.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|REST| C[Control plane: placement and state machine]
  C -->|gRPC| S[Source host agent]
  C -->|gRPC| D[Destination host agent]
  S -->|QMP| Q1[QEMU guest]
  D -->|QMP| Q2[QEMU waiting]
  Q1 -->|memory stream over a unix socket| Q2
```

## Stack

| Layer | Choice |
|---|---|
| Language | Go |
| Host agent | gRPC service that owns QEMU processes |
| Hypervisor | QEMU with software emulation (TCG), controlled over QMP |
| Guest | A 512-byte boot sector that rewrites a set amount of memory |
| API and page | REST with the Go standard library, one HTML page |
| Tests | `go test`, including a real migration where QEMU is installed |

## Run it

Needs Go 1.22 or newer and `qemu-system-x86_64` on a Linux host.

```bash
go test ./...
go run ./cmd/desk                 # http://localhost:8080
go run ./cmd/desk -once '{"busy_mb":24,"bandwidth_mbps":16,"downtime_ms":100,"deadline_s":8}'
```

Or in a container: `docker build -t desk . && docker run -p 8080:8080 desk`.

## Technical details

- **API:** `POST /api/migrations`, `GET /api/migrations/{id}`, `POST /api/place`, `POST /api/drain`, `GET /api/compare`, `GET /api/fleet`, `GET /health`.
- **Limits:** guest memory is 64 MB, the rewritten part 1 to 32 MB, the deadline at most 45 seconds. Only the last 20 runs are kept, and every visitor can see them.
- **Placement model:** vCPU can be overcommitted 4 to 1, memory cannot, and 8 GB per host is held back. NUMA, storage and network are not modelled.
- **libvirt:** the domain XML is generated to show the definition. No libvirt daemon runs here, the agent talks to QEMU directly.
- **Drain time:** an estimate of one full memory copy per VM at the chosen link speed. Pages rewritten during a copy are not counted.
- **Privacy:** no accounts, no stored input.
