# MCP fleet control plane

A small control plane for a fleet of tenant tool servers (MCP servers). It places each customer's servers on nodes across three zones, keeps working when a node or a whole zone disappears, and writes the Nomad job files and Terraform node map from the live placement. When something breaks, a language model proposes the one fix to make, and code checks that proposal on a copy of the cluster before a person approves it.

Live demo: https://mcp-fleet-control-plane.demo.tanglement.ai

## Try it (3 minutes)

1. **Break something.** Open the page: "Zone c loses power" is loaded. Four nodes are down and two instances have nowhere to run.
2. **Ask the copilot.** The page shows who answered (the model or the built-in planner), what it said, and the checker's verdict: problems before and after, instances touched. If the model's answer is not a valid action, or the checker refuses it, the page says so and shows the rule planner's answer instead.
3. **Approve, repeat.** Approve the action; the audit log records it. Ask again until the cluster is green.
4. **Wrong proposals.** "Unknown node", "40 replicas" and "Drain busiest node" are refused, each with the reason.
5. **Other incidents.** A single node loss (nothing to do, the scheduler already healed it), a tenant moving to dedicated hosting, a scale request the pool cannot hold, a patch window.
6. **Eval and Export.** Eval shows per-class numbers. Export shows the Nomad jobs and Terraform for the current state.

All data is synthetic.

## Why it is built this way

- Placement, failure handling and every verdict are plain Go code. The model only picks among five named actions; it never edits cluster state.
- A proposal is simulated on a copy first. It is refused if it names a node or workload that does not exist, leaves problems behind, or touches more than 8 instances at once.
- The page works with no model at all, and labels which tier answered when one does.

## Technical details

- Go 1.22, standard library only. State is derived on every request from a scenario plus the list of approved actions, so the server keeps nothing between requests. The browser UI is plain HTML and JavaScript embedded in the binary. Container: static binary on distroless, 96 MB limit.
- `internal/fleet/place.go`: instances are ordered by priority; an instance stays where it is while its node is up, so a failure moves only that node's instances. New instances go to a node that is up, not cordoned, fits CPU and memory, holds no other replica of the same workload, and respects dedicated-tenant isolation; ties prefer an unused zone, then a node already hosting the tenant, then a hash. `Check` reports overcommit, unplaced instances, isolation breaches, instances on cordoned nodes, and replicas confined to one zone. `Headroom` kills each node in turn and reports those whose loss strands an instance.
- `internal/fleet/action.go`: actions are `drain`, `pause`, `scale`, `isolate`, `noop`. `ParseAction` extracts the first action-shaped line from free text. `Judge` applies the action to a clone and accepts it only if it improves the problem count (or keeps a clean cluster clean) within the blast-radius limit.
- `internal/fleet/plan.go`: the rule planner (isolate on breach, drain a cordoned node, scale a requested workload to the largest size that fits, otherwise pause the workload whose pause removes the most problems, lowest priority first). The model sees only a short text summary.
- `internal/fleet/export.go`: Nomad HCL per workload (`distinct_hosts`, datacenter spread, pool constraint) and a Terraform node map with `for_each` over active nodes.
- `internal/llm`: client for the shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`). HTTP 429 and errors fall back to the rule planner and are labelled.
- Tests: `go test -race ./...`. Eval: `go run ./cmd/fleetplane eval` runs ten incidents in five classes through the planner and checker (first action right, cluster cleared), eight wrong proposals that must all be refused, three good ones that must be accepted, and six reply-parsing cases; it exits non-zero on any miss.
- Run: `./run.sh` or `docker build -t mcp-fleet-control-plane . && docker run -p 8080:8080 mcp-fleet-control-plane`. `GET /health` returns `ok`.
