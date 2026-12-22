# swarm-training-rehearsal

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://swarm-training-rehearsal-demo.tanglement.dev

![rehearsal screen](docs/screenshot.png)

A team training a model on machines it does not control has one worry: home connections are slow, they drop data, and people switch their computers off mid-run. This page rehearses such a run before any money is spent on graphics cards. It shows how long the run takes, how much work is thrown away, and whether it survives a crash. All nodes, networks and training data are invented.

## Try it

1. Open the page. It runs the default swarm twice and shows **Wait for every node** next to **Quorum with a deadline**: hours to finish, **Rounds thrown away** and **Data sent for nothing**.
2. Set **Leaves per node per hour** to `6` and press **Run rehearsal**. The waiting run throws away many more rounds, or does not finish.
3. Tick **Corrupt the newest checkpoint** and press **Run rehearsal**. Under **What happened** you will see the bad checkpoint fail its checksum and an older one restored.
4. Press **Fleet as code**, then **Reset state**, **Plan** and **Apply**. Then press **A second operator applies the same plan**: it is refused because the plan is out of date. **Show Terraform** prints the matching `main.tf.json`.
5. Press **Network shaping**, then **Generate commands** for the Linux `tc` rules that reproduce these links on real hosts.

## Why it is built this way

- The coordinator is ordinary `asyncio` code with real timeouts and cancellation, run on an event loop with a virtual clock. Hours of swarm time take seconds, and the same seed gives the same result.
- Departures are drawn before the run, so both policies face exactly the same ones. The comparison is about the policy, not luck.
- A checkpoint blob is written first and its manifest entry last, with a checksum and a conditional write. A half-written or damaged checkpoint is skipped, not loaded.
- The checkpoint holds the optimizer state as well as the weights, so training carries on where it was after a restore instead of jumping.
- Packet loss does more than add retries. It caps throughput by the Mathis TCP bound, so a fast link with loss behaves like a slow one.

## Technical details

- Python 3.11, FastAPI, NumPy, one HTML page with no build step.
- `rehearsal.py` is the coordinator: heartbeats, quorum, deadline, restart and restore. `net.py` models the links. `store.py` is an in-memory object store with S3-style conditional writes. `fleet.py` plans and applies the fleet and writes Terraform JSON. `/metrics` is in Prometheus format.
- The model is a small real network trained on an invented three-class spiral. The amount of data each node transfers is set to what a much larger model would send.
- Tests: pytest covers the virtual clock, the loss bound, the retry limit, checkpoint fallback, conditional writes, both policies, repeatability, the stale-plan refusal and the API.
- Not included: real cloud calls, a real S3 bucket, GPUs, peer to peer transfer or NAT traversal. Nodes talk to one coordinator.

```sh
docker build -t swarm-training-rehearsal . && docker run -p 8080:8080 swarm-training-rehearsal
```
