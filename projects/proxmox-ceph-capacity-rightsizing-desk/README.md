# proxmox-ceph-capacity-rightsizing-desk

A desk for the engineer who owns a self-run Proxmox and Ceph platform across OVH, Hetzner and bare metal, with some workloads left in AWS and GCP.

The first screen answers three questions. Can each Ceph cluster lose a node and still do a rolling upgrade? Which VMs are bigger than their 30-day peak needs? And of the money that resizing saves on paper, how much will actually show up in an invoice?

## Try it

1. In the Ceph table, `fsn-prod` is under the nearfull line today but would pass it if one node died, so the upgrade is blocked until disks are added.
2. Tick the Hetzner dev replicas and the AWS CI runners, then build the plan.
3. The AWS saving lands on the next invoice. The Hetzner saving does not: dedicated servers bill flat, so it is freed capacity until a whole node can be cancelled.
4. The last table checks earlier changes against real invoice months, including one that a Savings Plan commit swallowed.

## Technical details

- Python 3.11, FastAPI, one static page. All numbers are deterministic sample data; no external calls.
- Node-loss check: used raw TB must stay below 85% of the raw capacity left after the largest node goes. Days of room are growth-driven. Replicas: 3.
- Rightsizing targets 60% p95 CPU, 75% memory (60% for databases such as PostgreSQL, ClickHouse and Aerospike). Workloads above 80% CPU or 85% memory are never shrunk.
- A change is "verified on the bill" when the invoice fell by at least 90% of the expected saving.
- Endpoints: `/health`, `/api/ceph`, `/api/rightsizing`, `POST /api/rightsizing/plan`, `/api/bills`.
- `./run.sh setup|serve|test|lint`.
