# ai-deployment-platform-slo-desk

An on-call desk for a platform that deploys AI apps onto GPUs. It takes a page, investigates it from metrics, deploy events and runbooks, shows every query it ran and every piece of evidence it used, proposes fixes that wait for a person to approve them, and drafts the blameless postmortem. It also carries the starting kit for a team that has no SLOs yet: tiers, 30-day error budgets, a freeze policy and ready-to-paste burn-rate alert rules.

**Live:** https://ai-deployment-platform-slo-desk.demo.tanglement.ai. All services, metrics and events are synthetic and fictional.

## Try this (about 3 minutes)

1. Press **1. Investigate a bad release**. Errors on the inference gateway jumped one minute after a deploy. The agent scans 18 series, finds when each moved, reads the deploy log, checks the burn rate, then tests six hypotheses and shows which criteria passed or failed. A second, unrelated deploy sits in the same window; the agent ignores it, and the written conclusion names the right one. GPU memory rising at the same minute is listed as correlated evidence. Click any evidence chip to open the metric slice, event or runbook text behind it.
2. Press **2. Propose the rollback (waits for approval)**. Press **Try to run without approval**: it is refused and logged. Press **Approve** and it runs in the simulator. The audit log is hash-chained and shows "chain verified".
3. Press **3. A page that needs no action**. A two-minute spike paged on a single 5-minute window, but the 30-minute window never burned. The answer is **No action**, with the runbook that says to tune the alert.
4. Press **4. Draft the postmortem**. Impact is computed from the error series (share of the 30-day budget spent, whether a postmortem is required), the timeline comes from the events, and the action items are sorted into prevent, detect and mitigate.
5. Press **5. Show the eval**: 48 generated incidents over six causes, per-cause scores and the gates.
6. Open **SLO kit** (tiers, budgets, alert rules per service), **On-call load** (14 days of synthetic pages, triaged by the same agent) and **Ask the runbooks**.

Tick the optional box to let a free hosted model word the summary. The page names the model that answered and says so when its answer was rejected or the model was busy.

## Why it is built this way

- **Code decides, the model words.** Causes, numbers and recommended actions come from tested detectors, burn-rate arithmetic and the runbooks. A model may rephrase; its text is kept only if it names the right service and invents no number.
- **Every conclusion cites its evidence.** Evidence ids resolve to a metric slice, a log event or a runbook section, and the eval checks that every id resolves.
- **Mutating actions are gated.** Rollbacks, scale-ups and failovers are proposed, approved by a person, simulated and logged. Read-only checks run freely.
- **It knows when to stay quiet.** Noisy alerts and alerts inside an approved maintenance window produce no action. A case no hypothesis fits produces "escalate".
- **GPU and node signals are part of the correlation.** GPU memory, restarts, XID errors, node count and RPC peer lag are tested alongside deploys and traffic, which is what separates a bad model-server release from a traffic surge or a drifted autoscaler.
- **Works offline.** No key is needed.

## Run locally

```bash
cd projects/ai-deployment-platform-slo-desk
./run.sh setup
./run.sh serve     # http://127.0.0.1:8032
./run.sh test
./run.sh lint
./run.sh eval      # 48 incidents, exits non-zero if a gate fails
```

Set `LLM_GATEWAY_URL` to use the shared gateway for wording.

## Technical details

- Python 3.11, FastAPI, one static page with inline SVG charts. No database: telemetry is regenerated from `(scenario, seed)`, approvals live in memory (capped at 300 sessions). Container listens on `$PORT`, `GET /health`, 256 MB.
- `generate.py`: 18 one-minute series per incident (90 samples), events, services and tiers. The agent never sees the stored cause; tests assert it is not leaked into events.
- `detect.py`: change-point classifier (normal, step, drift, spike, transient) against a 30-sample baseline with a per-series noise floor.
- `slo.py`: budget minutes (`30 days x (1 - objective)`), burn rate, the 5-minute and 30-minute multi-window rule (14.4x and 6x) and a Prometheus rule generator.
- `agent.py`: fixed tool sequence (`get_alert`, `scan_metrics`, `change_point`, `list_events`, `burn_rate`, `test_hypotheses`, `search_runbooks`). Six hypotheses, each a list of required and optional criteria with evidence ids; the supported one with the best score wins, ties go by a fixed priority.
- `runbooks.py`: 12 sections, BM25 retrieval, each with read-only and mutating steps. `actions.py`: propose, decide, execute with a SHA-256 hash chain.
- `oncall.py`: 60 synthetic pages over 14 days, each triaged by the real agent; "no action" share and the rules worth automating are measured, not assumed.
- Eval (`evaluate.py`): 6 causes x 8 seeds, plus evidence resolution, approval gate, no-action correctness, runbook match and 12 retrieval questions. All gates pass offline, and 20 further unseen seeds per cause are checked in the tests (at least 95 percent). The generator and the agent were written together, so this is a regression gate on synthetic data, not evidence about real incidents.
- Shared LLM gateway: wording of the investigation summary and runbook answers, short outputs only. Guided requests are in the gateway pre-warm file.
