# multi-provider-gpu-fleet-console

![The fleet: every cluster from every provider on one screen](docs/screenshot.png)

A console for a lab that runs GPU clusters at several providers and on its own site. It shows every GPU as one fleet, sells the hours nobody is using, takes them back when a training run needs them, and keeps each customer's data and clusters walled off.

**Live:** https://multi-provider-gpu-fleet-console.demo.tanglement.ai (synthetic clusters, no real GPUs or money; your session is private to you)

## Try it in three minutes

1. **See the fleet.** Four clusters, 144 GPUs, what each node is doing and what the idle ones cost this week.
2. **Press Sell idle GPUs.** Idle nodes are cordoned and rented to a simulated buyer. The broken node and the on-site cluster with restricted data are left alone, and the node with a booked job is only sold until that job needs it.
3. **Press Find me GPUs.** The box already says "I need 16 H100s for 8 hours tonight to finetune on the speech corpus". They are rented out, so it tells you which two to take back, next to where the data already is. Take them back, then run the job.
4. **Press Try restricted data.** The job can only go to the site the data is not allowed to leave.
5. **A quieter pager.** 94 raw alerts are three problems, two worth waking someone for. Cordon a node and draft the customer update.
6. **Walls between customers.** Try to open another company's cluster, then switch person to see what a researcher or a finance user can and cannot do.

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
