# multi-silicon-gpu-cloud-console

![The fleet: every cluster from every provider on one screen](docs/screenshot.png)

A console for an AI cloud that runs Kubernetes GPU clusters across regions, cloud providers and its own data center, on mixed silicon (H100, A100, MI300X). It shows every GPU as one fleet with per-node utilization, turns raw GPU alerts into a few incidents, cordons and taints idle nodes, recalls capacity for a large job next to its data, and keeps each customer's clusters walled off.

**Live:** https://multi-silicon-gpu-cloud-console.demo.tanglement.ai (synthetic clusters, no real GPUs or money; your session is private to you)

## Try it in three minutes

1. **See the fleet.** Four clusters, 144 GPUs, what each node is doing and what the idle ones cost this week.
2. **Press Sell idle GPUs.** Idle nodes are cordoned and rented to a simulated buyer. The broken node and the on-site cluster with restricted data are left alone, and the node with a booked job is only sold until that job needs it.
3. **Press Find me GPUs.** The box already says "I need 16 H100s for 8 hours tonight to finetune on the speech corpus". They are rented out, so it tells you which two to take back, next to where the data already is. Take them back, then run the job.
4. **Press Try restricted data.** The job can only go to the site the data is not allowed to leave.
5. **A quieter pager.** 94 raw alerts are three problems, two worth waking someone for. Cordon a node and draft the customer update.
6. **Walls between customers.** Try to open another company's cluster, then switch person to see what a researcher or a finance user can and cannot do.

## Why this fits a GPU cloud platform engineer role

- **Multi-cluster operation from one place.** Four clusters at three providers and one data center, each read through the Kubernetes node and `batch/v1` Job APIs, shown as one fleet with GPU utilization per node.
- **Scheduling with taints and cordons.** Lending and recalling capacity is done with cordon plus a `NoSchedule` taint and reversed exactly, the same levers used to steer GPU workloads with node affinity and tolerations.
- **Placement next to the data.** A request for GPUs is placed on the cluster that already holds the dataset, and data that must not leave a site keeps the job there.
- **GPU fault monitoring and alerting.** 94 raw alerts (GPU Xid errors, node not ready, evictions, zero GPU utilization, thermal throttling) are grouped into three incidents, two of them worth paging for; the operator cordons the node and drafts the customer update.
- **Tenant isolation.** Every read and write is scoped to the signed-in organization; another customer's MI300X cluster answers "not found".

## Why it is built this way

- **The model reads, code decides.** A model turns the sentence into a request. Code rejects the reading if a GPU type, count, hour figure or dataset is not in your words, and then fixed rules take over. Placement, selling and recall are never the model's call. The screen always says which one answered.
- **A customer update cannot invent numbers.** A drafted message is thrown away if it contains a number the alert does not.
- **One door to every cluster.** Each read and write looks the cluster up inside the signed-in person's organization, so another customer's cluster answers "not found", not "forbidden".
- **Selling capacity must be safe to undo.** Selling cordons and taints the node; recall reverses exactly that.

## What is simulated

The clusters, utilization history, alerts, prices, marketplace buyer and sign-in are made up. The cluster API is an in-memory server that speaks the Kubernetes REST paths and object shapes; no real cluster is contacted. State lives in memory; there is no database. Sign-in lets you pick a person, standing in for an identity provider.

## Technical details

Go (standard library only) with a TypeScript console compiled in the image build.

| Path | What it does |
|---|---|
| `internal/kube` | Client for nodes (list, cordon, taint) and `batch/v1` Jobs, plus the in-memory API server |
| `internal/fleet` | Organization scoping, idle detection, offer and recall, placement, alert grouping, audit |
| `internal/authz` | Signed identity tokens, group to role mapping per organization |
| `internal/assist` | Model calls and the checks on their answers |
| `internal/server` | HTTP API, one private copy of the demo per visitor |
| `cmd/fleetconsole/web` | The console |

Run the tests: `go test ./...`

Run it: `docker build -t fleet . && docker run -p 8080:8080 fleet`. Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint for the model; without it the rules answer and the screen says so.
