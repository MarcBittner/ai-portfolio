# outage-replay-pilot-workbench

Replay a production outage through a root-cause agent, check every piece of evidence it cites, then scope a customer pilot from the tools that customer actually runs.

**Live:** https://outage-replay-pilot-workbench.demo.tanglement.ai (synthetic data, no sign-in)

## Try this (about three minutes)

1. Open the page. The first outage, orders timing out after a release, and a profile for a payments company on Kubernetes are already selected. Press **Play replay**.
2. Watch the agent go through four points in time. It starts unsure and says so. Once enough new error patterns have appeared after a change, it names that change and lists the log lines, the slow trace span and the change record behind it. Decoy changes (a docs deploy, a log-level tweak, an autoscaler event) are listed as ruled out.
3. Press **Write the RCA**. A model names the cause and the evidence ids. Code keeps the draft only if it cites the causing change, every id it cites is in the evidence, every number is one it was given and the direction of the change is right; otherwise you see the deterministic text and the reason. The label says which model answered.
4. Switch the profile to **Marketplace on a log platform** and pick **Payments cannot reach the database**. This customer has no infrastructure-as-code change feed, so the agent abstains and says which feed is missing. The scorecard shows the miss.
5. Open **Pilot plan**: read-only connectors for the chosen tools, which incident classes that setup can and cannot diagnose, success criteria, a four-week plan, a security and procurement checklist, and a drafted follow-up note.
6. Open **Eval** for accuracy over 32 seeded outages and a table that removes one signal at a time.

## What it shows

- **Evidence you can check.** Every claim points at a log line, trace span or change record by id. The ids resolve to the underlying record on the page.
- **Code decides, the model narrates.** Which change is the cause is decided by tested code: a change is a candidate when a new error pattern first appears within five minutes after it, near it in the service graph, and shares a distinctive word with it. The agent abstains when the best score is low or two changes are close. The model only phrases the result.
- **Pilots are scoped from the customer's stack.** Each tool provides some signals (logs, traces, deploy, infrastructure-as-code or flag changes). Remove a signal and the agent loses the incident classes that need it, which is what a pilot plan has to say before the first call.
- **It can say "I do not know".** The fourth outage has no cause; the agent must abstain, and the eval fails if it names one.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8032
./run.sh test
./run.sh eval     # prints the tables and writes eval-report.md
```

Set `LLM_GATEWAY_URL` to use a model; without it everything still works with deterministic text.

## Technical details

- Python 3.11, FastAPI, standard library only beyond that, one static page. State is in memory; each outage is regenerated from its seed.
- `scenarios.py`: four seeded 30-minute outages (logs, spans, change events). Minutes 0 to 8 are the baseline; the fault starts at minute 10 to 13 and the alert fires three minutes later. Ground truth is stored beside the data and used only for grading. Decoys: an unrelated deploy, a config change before the fault, an autoscaler event after it, and baseline warnings that repeat in every window.
- `analysis.py`: templates are log lines with digits masked. A template is new if it never appears in the baseline and appears at least four times. Score is shared words times log2(1 + count), summed over linked templates. Cause needs a score of 5 and 1.5 times the runner-up. Evidence is the change, up to four log lines (earliest per template) and the slowest trace edge.
- `replay.py`: replays at the alert, +2, +5 and +10 minutes using only data ingested by then, resolves ids, and grades against the truth (minutes to correct, evidence recall and precision, wrong causes).
- `pilot.py`: tool to signal table, coverage per incident class, checklist items with ids the note can cite.
- `narrate.py`: gateway call plus the check above. The gateway reports which tier answered; the page shows it.
- `evaluate.py`: 4 classes x 8 seeds plus a one-signal-removed table. The gate is correct at least 0.95, recall and precision at least 0.8, zero wrong causes. A test weakens the analysis on purpose to show the gate can fail.
- Limits: the incidents and the analysis were written together, so the eval measures consistency on synthetic outages, not real-world accuracy. The word-overlap link is simple on purpose and would need log-template mining and service topology on real data. The "manual minutes" figures are the recorded timelines of the synthetic incidents.
- Deploy: Dockerfile, `$PORT`, `GET /health`, 256 MB. The guided gateway requests are in `projects/llm-gateway/prewarm.jsonl`.
