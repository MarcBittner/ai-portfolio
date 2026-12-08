# chaos-experiment-postmortem-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A chaos-engineering and disaster-recovery lab for a small service that runs partly in the cloud and partly in on-premises data centers. You pick a failure (kill a pod, slow a database, stress the CPU, lose an availability zone, cut the link to the data center), run it against a simulated service graph, and watch the error budget burn. An abort rule stops the experiment when the burn rate says so. The lab then suggests fixes by re-running the simulation with each one applied, and drafts a blameless postmortem.

**Live:** https://chaos-experiment-postmortem-lab.demo.tanglement.ai. The service is a toy and every result is computed by a small model, not measured.

## Try it in three minutes

1. Read the service map: six services, which zone each replica lives in, and how each caller retries. The objective is 99.9% success, with a steady-state hypothesis of 99.5% success and p99 under 300 ms.
2. In the ranked list click **pod_kill-session-cache** and press **Run experiment**. The cache is optional, so losing it should be harmless. It is not: the caller retries three times with no circuit breaker, workers pile up, and the API saturates. The chart shows the abort rule firing and the budget burned with and without it.
3. Press **Draft postmortem**: the timeline, the contributing factors derived from the run, and action items. Press **AI note** for a plain-language summary from the shared model, labelled with the tier that answered.
4. Press **Apply** on a suggested fix. The same experiment now holds. Applying the circuit breaker holds it too, at the cost of higher latency, which the numbers show.
5. Run **partition-onprem-link**, the disaster-recovery drill. One fix is not enough (the signing agent is also on-premises); the lab suggests the second one after you apply the first.
6. Open **Experiment as code** under any run: the Chaos Mesh style manifest and the abort rule, ready for a GitOps repository.

## Why it is built this way

- A chaos tool that only injects faults teaches little. The loop that matters is hypothesis, experiment, abort guard, finding, fix, re-run, so each step is one click.
- The simulator is small enough to read in one sitting, so every number can be explained. Retries, timeouts, worker limits and replica placement are the causes of the cascades it shows.
- The model only phrases results the code already computed. A reply is shown only if every number in it appears in the facts and it passes a blameless check; otherwise a template is shown and the label says so.
- Fix suggestions are not hand-written per experiment: each candidate fix is applied and the simulation re-run, and only fixes that improve the outcome are offered.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is rebuilt on start.
- `sim.py`: fixed-point solver over the dependency graph. Per service: replicas by zone, worker concurrency, base latency; per call: fan-out, timeout, retries, criticality, breaker. Faults: pod kill, added latency, CPU stress, zone loss, cloud to on-premises partition.
- Timeline: 30 minutes, fault from minute 10 for 10 minutes. Abort guard: burn rate above 14.4x for 2 minutes, the fast-burn paging rule. Recovery is 2 minutes, or 6 when a retry storm is detected (modelling assumption).
- `lab.py`: ranking by budget burned, what-if fixes. `manifest.py`: Chaos Mesh custom resources plus the abort rule. `postmortem.py`: draft from the run. `llm.py`: shared gateway client with grounding check. `evaluate.py`: known-answer checks (four seeded weaknesses found, each fix clears its experiment, nothing else regresses).
- Endpoints: `/api/topology`, `/api/experiments?fixes=`, `/api/run/{id}?fixes=`, `/api/postmortem/{id}`, `/api/narrate`, `/api/eval`, `/health`.
- Not modelled: real Kubernetes, request-level variance, multi-region replication lag. Latency-only experiments have no automatic fix on purpose.
- Tests: `pytest -q` (core, API, eval). Deploy: `Dockerfile`, listens on `$PORT`, 192 MB.
