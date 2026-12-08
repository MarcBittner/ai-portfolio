# sre-pairing-copilot

An SRE desk for a multi-tenant platform with thousands of customer tenants. It does three jobs a reliability engineer pairs with an AI assistant on, and keeps the numbers out of the model's hands.

**Live:** https://sre-pairing-copilot.demo.tanglement.ai (synthetic data only)

## Try this (about 3 minutes)

1. **Incident to postmortem.** The first scenario, "Errors right after a release", is already analysed. Read the timeline, the burn rate, and the release decision: with most of the monthly error budget already spent, releases freeze. Then click the last scenario, "Loud 404s from a scanner": the desk says there is no customer impact and tells you to tune the alarm instead of paging.
2. **JVM triage.** Open the JVM tab and press Analyse on the pre-filled garbage collection log: the heap never comes back down, so it points at a leak. Then pick "Requests pile up behind one lock": eight threads are blocked on a lock whose owner is waiting on the network.
3. **Infrastructure PR review.** Press Review on the pre-filled Terraform diff: wildcard permissions, an open SSH port, a password in the code and a service without an alarm. Then pick "Scoped role with its alarm": it approves.
4. **Eval tab.** Per-class precision and recall for every rule, and a pass or fail gate.

Leave "Use the language model" ticked to see the model's part. When the free small model answers, the page says so.

## Why it is built this way

- **Code decides, the model words.** Burn rates, blast radius, GC pause statistics, lock owners, IAM findings and dollar estimates are computed by tested code. The model writes one summary sentence or ranks which finding to open first.
- **Model output is checked.** A summary with digits, or one that does not name the service, is rejected and a template is shown with the reason. A "look first" answer must name a real finding id. A failed or missing model never blocks the result.
- **It can say nothing.** A healthy GC log, a scanner storm and a clean diff all come back with no findings.
- **Honest limits.** Telemetry is synthetic, error logs are sampled, the prior error-budget spend is an assumed figure, and prices are list-price assumptions.

## Run locally

```bash
./run.sh setup
./run.sh serve   # http://127.0.0.1:8030
./run.sh test
./run.sh eval
```

Set `LLM_GATEWAY_URL` to use a model; without it the desk runs fully offline.

## Technical details

- Python 3.11, FastAPI, one static page. No database; state is rebuilt on start. Container listens on `$PORT`, `GET /health`, 256 MB.
- `scenarios.py` generates five seeded scenarios of per-minute metrics, sampled error logs and change events for five services (load balancer, ECS API, DynamoDB config, EventBridge to Lambda, LAMP storefront).
- `incident.py`: onset is three consecutive minutes above max(5x baseline, 1%); recovery is the first minute back near baseline; multiwindow burn rate (5 and 60 minutes, page at 14.4x on both); error budget remaining drives the release freeze (under 25%). Cause class: a deploy or config event on the first service within 15 minutes before onset means a change; otherwise the dominant error code decides (throttling with one tenant over 60% of lines is a hot tenant).
- `jvm.py`: parses unified-logging G1 pause lines (p99, full GCs, humongous allocations, post-GC heap trend by least squares, GC overhead) and `jstack` dumps (lock owners, waiter counts, wait-for cycles, owner blocked in socket I/O).
- `iac.py`: parses added resource blocks of a Terraform diff; rules for wildcard IAM actions and resources (with an allowlist for calls that need `*`), missing alarms, NAT gateway, fixed DynamoDB capacity, large instances, internet-open ingress and credentials in code.
- `narrate.py` and `incident.with_summary` call the shared gateway (`/v1/chat/completions`) with small `max_tokens` so the CPU lane answers; replies are validated before display.
- `evaluate.py`: 5 incident cases and 8 labelled GC, thread and diff cases, scored per finding class; the gate requires 1.0 on all three summary numbers. The cases were written alongside the rules, so the eval guards against regressions; it is not evidence of coverage on real traffic.
- API: `POST /api/incident`, `POST /api/jvm`, `POST /api/iac`, `GET /api/eval`, `GET /api/samples/{kind}/{id}`.
