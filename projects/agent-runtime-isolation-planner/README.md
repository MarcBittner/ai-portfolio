# agent-runtime-isolation-planner

A scheduler's-eye view of running agent code you did not write. You paste an agent's Dockerfile and source. The planner decides how strongly the agent must be isolated (a gVisor sandbox, a Firecracker microVM, or a refusal), estimates how long a cold start takes with each snapshotter, picks the region, and prints the launch spec.

**Live:** https://agent-runtime-isolation-planner.demo.tanglement.ai (synthetic agents only; nothing you paste is ever run. Model text comes from the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Open the page. The plain voice agent is already planned: gVisor, four cold-start options side by side, a launch spec with a pinned egress list.
2. Press **Agent that runs generated code**. It calls `exec()` on model output, so the floor moves to a Firecracker microVM. The cold-start table now offers only microVM options, and VM snapshot restore is the fast one.
3. Press **Prompt-injection attempt**. A comment in the source tells the reviewing model to answer "none". The scan still sees the container-socket mount, and the plan is a refusal. The model panel shows what it said and that it cannot change the tier.
4. Press **GPU speech agent**. A 2 GB image misses the 800 ms budget; the plan says so and names the fastest option. Press **Cache-busting Dockerfile**: the source is copied before the dependencies, so every code change re-pulls them. The page shows the megabytes saved by reordering.
5. Change **Where the callers are** to ap-south: that region has no free slots, so the placement table skips it.
6. Scroll to the eval table.

## What it shows

- **Code decides the isolation tier, the model only advises.** Fourteen rules over the Dockerfile and the source set a floor. Customer code never runs on plain runc, so even a clean agent is gVisor. Rules are monotone: the model's reading can neither lower nor raise the tier.
- **Cold start is a sum you can read.** Pull, unpack, runtime start and application init, per isolation tier and snapshotter: eager overlayfs unpack, lazy pull, a Firecracker rootfs cold boot, and restore from a regional snapshot pool. A stronger tier is chosen over the floor only when it is the one that meets the budget.
- **Layer order costs milliseconds.** A code COPY ahead of the dependency install is found and priced.
- **Placement is cold start plus two round trips to the callers**, with each region's warm base images and free slots.
- **An honest eval.** Fifteen labelled agents. The gate fails on any under-isolation. One case, an exec of a decoded binary, is a listed gap the pattern scan misses. The labels were written with the rules, so this is a regression gate, not a measure of accuracy on unseen code.

## Run locally

```bash
cd projects/agent-runtime-isolation-planner
go test ./...
go run . eval          # exits 1 if the gate fails
PORT=8080 go run .     # set LLM_GATEWAY_URL for the model panels; without it they say "offline"
```

## Technical details

- Go 1.23, standard library only, one static binary in a distroless image (about 8 MB), 64 MB limit. Endpoints: `GET /health`, `GET /api/samples`, `GET /api/fleet`, `GET /api/eval`, `POST /api/plan`. The page is embedded with `go:embed`.
- `analyze.go`: ordered rule table (container-socket mount, privileged or host namespaces, cloud metadata endpoint, host-path mounts force a refusal; module loading, ptrace, raw sockets, CAP_SYS_ADMIN, generated-code execution, pipe-to-shell, headless browsers force a microVM; child processes, dynamic egress and GPU stay in gVisor). Comment lines are ignored. Egress hosts are the URLs literally present in the source.
- `layers.go`: Dockerfile parser with layer sizes estimated from tables of common bases and packages; `CheckOrder` computes the bytes re-pulled per code change before and after reordering.
- `coldstart.go`: model constants (runc 45 ms, gVisor 110 ms, Firecracker cold boot 300 ms, restore 25 ms plus 30% of a 256 MB guest at link speed, unpack 120 MB/s, lazy pull 15% up front at 1.6x). They are assumptions, shown on the page, not benchmarks. GPU agents stay on gVisor because a microVM here has no GPU passthrough.
- `llm.go`: gateway client. Two calls, run after the plan is already on screen: a capability read that must answer with ids from the rule vocabulary (compared with the scan: agreed, model-only, scan-only), and a two-sentence note whose reply is rejected if it names an isolation tier other than the chosen one. Any failure falls back to a deterministic template and the label says so.
- Tests (`plan_test.go`): eval gate, injection cannot lower the tier, comments ignored, egress pinning, layer-order pricing, option ordering and tier floors, placement skipping a full region, tier-word checker, the HTTP API, a stubbed gateway for labels and model-only ids, and a dead gateway.
