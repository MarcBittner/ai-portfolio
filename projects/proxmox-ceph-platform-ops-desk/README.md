# proxmox-ceph-platform-ops-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A desk for the engineer taking over a self-run Proxmox and Ceph platform across OVH, Hetzner and bare metal, with some workloads still in AWS and GCP. The platform runs production subscription workloads and has to be owned end to end: capacity, upgrades, performance, incident response and the bill.

The first screen answers three questions. Where does every workload run and what does it cost? Can each Ceph cluster lose a node and still do a rolling upgrade while its OSDs stay fast? And of the money that rightsizing saves on paper, how much will actually show up in an invoice?

## Try it

1. Read the estate table: OVH, Hetzner and the colo rack run Proxmox and Ceph, while AWS and GCP hold the rest and carry most of the monthly bill.
2. In the Ceph table, `fsn-prod` is under the nearfull line today but would pass it if one node died, so its rolling upgrade is blocked until disks are added. `rbx-prod` can take one node out.
3. In performance, `rbx-prod` is on watch because its Proxmox nodes are overcommitted on CPU. `fsn-prod` has 14 slow ops and a hot OSD on `fsn-04`.
4. Open incident `INC-2317`: the timeline walks from the alert to the failing disk, and the runbook says what to check and in what order. `INC-2298` shows a resolved node reboot where the node-loss headroom held.
5. Tick the Hetzner dev replicas and the AWS CI runners, then build the plan. The AWS saving lands on the next invoice. The Hetzner saving does not: dedicated servers bill flat, so it is freed capacity until a whole node can be cancelled.
6. The last table checks earlier changes against real invoice months, including one that a Savings Plan commit swallowed and one that freed capacity but not money.

## Why it is built this way

- Capacity is judged with one node out, not as today's average. A cluster that is comfortable now can still be unsafe to upgrade because Ceph stops rebalancing past nearfull.
- A slow OSD is a root cause until proven otherwise. Performance rules separate slow ops, commit latency and Proxmox CPU overcommit, and every open incident names its cluster and its runbook.
- A saving is only real when the invoice moves. Usage-billed cloud lines fall on the next bill; flat-billed dedicated servers only save money once freed capacity lets a node be cancelled.
- Every number is deterministic sample data. The rules are plain Python and tested; nothing calls an external service.

## Technical details

- Python 3.11, FastAPI, one static page. All data is deterministic sample data; no external calls.
- Node-loss check: used raw TB must stay below 85% of the raw capacity left after the largest node goes. Days of room are growth-driven. Replicas: 3.
- Performance verdicts: any slow op means investigate; p95 commit latency above 25 ms is degraded, above 15 ms is watch; Proxmox CPU overcommit above 4x is watch.
- Rightsizing targets 60% p95 CPU, 75% memory (60% for databases such as PostgreSQL, ClickHouse and Aerospike). Workloads above 80% CPU or 85% memory are never shrunk.
- A change is "verified on the bill" when the invoice fell by at least 90% of the expected saving.
- Endpoints: `/health`, `/api/estate`, `/api/ceph`, `/api/performance`, `/api/incidents`, `/api/incidents/{id}`, `/api/rightsizing`, `POST /api/rightsizing/plan`, `/api/bills`.
- `./run.sh setup|serve|test|lint`.
