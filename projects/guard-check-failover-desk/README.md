# guard-check-failover-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://guard-check-failover-desk-demo.tanglement.dev

![Four load runs comparing single try with hedge and retry](docs/screenshot.png)

A company that runs AI agents checks each tool call before it happens, so the check sits in the path of every action. If a detector server dies or slows down, the agent either stalls or acts unchecked. This desk breaks a detector on purpose and shows what protects the checks, and how to release a new detector without letting a worse one take traffic. All traffic is invented.

## Try it

1. Leave **Fault** on *Slow one replica by 900 ms* and **Protection** on *Single try*. Press **Run 160 checks**. Some checks are **Unanswered**, good calls are blocked because of it, and **p99** sits at the 400 ms limit.
2. Set **Protection** to *Hedge, retry and circuit breaker* and press **Run 160 checks** again. **Unanswered** is 0 and **p99** is far lower.
3. Under **Release a new detector**, choose **v3** and press **Start rollout**. It stops at the first replica and lists the attacks v3 would now miss. v1 keeps serving.
4. Choose **v2** and press **Start rollout**. All three replicas are replaced while checks keep arriving, and the result says how many went unanswered.
5. Under **Screen one tool call**, press **Screen it**. The call that sends a secrets file away is blocked, with the replica and time taken.

The **Attacks rules missed** column is not zero on v1: one test attack is hidden in base64, and only v2 decodes it.

## Why it is built this way

- A second replica is asked after 90 ms instead of waiting for the first to time out. A slow replica still passes its health check, so health checks alone do not help.
- When no replica answers, the call is blocked by default. You can switch to letting it through and see the attacks that pass unchecked.
- A new detector has to do at least as well as the current one on a labelled set before it takes traffic. A faster detector that misses more is stopped after zero live requests.
- The faults are real: the replica is a separate process and it is killed, not marked as down.

## Technical details

- Go 1.22, standard library only. One binary runs as the gateway or as a replica; by default the gateway starts three replicas as child processes.
- API: `POST /v1/screen`, `POST /v1/traffic`, `POST /v1/rollouts`, `GET /v1/replicas`, `GET /health`, `GET /metrics` (Prometheus text). Unanswered checks are logged as JSON.
- Policy: 400 ms deadline, up to three replicas per check, a replica is ejected for 2 s after three failures.
- `deploy/k8s/guard.yaml` runs the replicas as a StatefulSet behind the same gateway (`REPLICA_URLS`), with probes, a disruption budget, zone spread and a network policy. The live demo does not run on Kubernetes, and the manifest has not been applied to a cluster. In that mode the fault and rollout buttons are refused.
- Tests (`go test -race`, run in CI) cover the slow and killed replica, fail closed and fail open, both rollout outcomes and the API.
- Not included: a real model (detectors are pattern rules with a simulated delay), sign-in, saved history. Visitors share one set of replicas.

```sh
go run .
```

Then open http://localhost:8080.
