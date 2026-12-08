# ci-workload-engagement-kit

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![a broken customer diagnosed](docs/screenshot.png)

The first thing to build for a large customer whose CI workload is growing. Give it a customer's queue inventory and 30 days of recorded pipeline runs. It finds what stands between the customer and a faster, cheaper pipeline, writes the engagement the way both sides would sign it (a deliverable, an estimate, exit criteria written first), generates the pipeline and queue files, and checks them against the recorded jobs before calling them ready. A language model then writes the scope statement for an executive, a platform lead or the product team; it never decides anything.

**Live:** https://ci-workload-engagement-kit.demo.tanglement.ai (once deployed). All customers are invented.

## Try it in three minutes

1. Press **1. Clean customer**. Two pipelines share a fixed pool; mornings are slow. The page lists the gaps with the runs they came from, the exit criteria, a before/after replayed on the recorded runs (p95 build 73 to 21 minutes, monthly compute $3,917 to $726), the generated files and ten validator checks, all passing. At the bottom, press a chip under **A new ask arrives**: "Add arm64 runners" is priced as added scope (+24 hours), "Two-day workshop" is routed out, "Quarantine flaky tests" goes to Product because other customers asked for it too.
2. Press **2. Broken integration**. A customer moving off a legacy CI server built its image queue without a container runtime. The files are *not* ready. Three failing steps are grouped into one cause with the log lines. Press **Apply this fix in the simulation and re-run**: the files turn ready.
3. Press **3. Nothing to build**. The pool already scales and builds are fast. The verdict is *decline*: the asks are a dashboard, training and a bulk migration, none of which moves a measured number.
4. Pick an audience and press **Write**; the text is labelled with the tier that wrote it. Open **Eval** for fourteen labelled scenarios.

## Why it is built this way

- Code decides, the model narrates. Gaps, estimate, readiness and verdict come from tested functions. The model's reply is shown only if every number in it is in those facts; otherwise a template is shown and the label says so.
- The deliverable is only ready when the validator passes on the YAML you can see and every agreed criterion is met.
- The before/after is a replay of the customer's own recorded runs, not a rule of thumb, and the replay must first reproduce the recorded p95 within 5% or the estimate is refused.
- Scope is policed: every ask is routed as in scope, a priced change request, routed out (training, bulk migration, hourly work) or a product gap seen at other customers.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/ci-workload-engagement-kit
pip install -e ".[dev]"
uvicorn ciengage.api:app --port 8050      # open http://127.0.0.1:8050
pytest -q
python -m ciengage.evaluate               # rewrites eval-report.md, exit 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written statements.

## Technical details

- **Data** (`data.py`). Three customers: queues (agents, account quota, price, tools, exposed secrets, static or autoscaled), pipelines with steps (duration, tools, secrets and artifacts the old jobs used, timeout) and about 8,600 recorded runs with arrival times, step durations and whole-pipeline retries. History is generated once by the replay model itself, so on this data the calibration check cannot fail by itself; the eval injects a stale export to show it firing. With a real export it would be a real test.
- **Replay** (`engine.simulate`). Event-driven, FIFO per queue; a sharded step takes N agents at once and adds 25 s of setup; autoscaled agents pay a 40 s cold start after 5 idle minutes. Static pools cost agents x price x 720 h; autoscaled cost busy agent-seconds x price x 1.1. Constants are assumptions, not measurements.
- **Gaps** (`engine.analyze`). Queue starvation (p95 wait above 20% of p95 build and above 2 min), a serial parallelisable step of at least 10 min and 40% of the pipeline, whole-pipeline retry waste, an idle static pool (under 35% busy).
- **Deliverable** (`engine._choose`). Searches shards and autoscale ceilings, within each queue's quota, for the cheapest setup that cuts p95 by 40%, keeps p95 wait under 120 s and stays within the budget cap. Emits one pipeline YAML per target pipeline plus `queues.yml`.
- **Validator** (`engine.validate`). Re-reads the YAML text: parses, queues exist, tools and secrets the old jobs used are on the queue, artifacts still collected, timeouts cover the replayed p95 plus 25%, ceilings within quota, replay matches history, every recorded run replays. Seven causes: `queue_unknown`, `tool_missing_on_queue`, `env_secret_missing`, `artifact_path_mismatch`, `timeout_below_p95`, `quota_ceiling`, `history_stale`; each carries a fix id that the simulation can apply.
- **Verdict** (`engine.decide`). No gap: decline. Unmet deal-breaker (budget cap): decline. Open causes or unmet criteria: proceed after a fix. Otherwise proceed. The effort estimate is a rule table (24 h base, 12 per pipeline, 8 per queue, 16 for legacy translation), not a prediction.
- **Scope guard** (`engine.classify`). Keyword routing of free-text asks; product gaps need the same pattern asked by at least one other customer.
- **Model path** (`llm.py`). One call per statement to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 90, visitor id forwarded; tier and label shown. Guided inputs are fixed, so they are served from the gateway cache (`llm-gateway/prewarm.jsonl`). A busy, offline, unreachable or ungrounded reply falls back to the template.
- **Eval** (`evaluate.py`, report in `eval-report.md`). 14 scenarios of customer plus hand-injected faults, 3 gap-detection checks and 10 labelled asks. Gate: verdict and readiness 100%, causes at least 90%, gaps match, asks at least 90%. The faults and labels are the author's, so this checks the logic on known cases, not coverage of real customers.
- **Limits.** No live CI connection; FIFO replay ignores priorities and job dependencies across pipelines; YAML is Buildkite-shaped but not run against a real account.
- **Hosting.** One container, 256 MB, no database, state rebuilt on start. Python 3.11, FastAPI, PyYAML, a single static page.
