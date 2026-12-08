# gpu-fabric-network-monitor

A network monitor for a GPU training fabric. A degraded link on one node slows every GPU in the training job, so the page measures what a fault costs in **lost GPU-hours**, checks the declared cabling and firmware (a NetBox-shaped source of truth) against what the fabric reports, and an agent explains the likely cause with evidence. Anything that changes the network is proposed and waits for a person to approve it.

**Live:** https://gpu-fabric-network-monitor.demo.tanglement.ai. The fabric is synthetic: 2 spines, 4 leaves, 8 GPU nodes of 8 GPUs, 400G links, fictional readings.

## Try this (about 3 minutes)

1. Press **1. Investigate the optic alarm**. An uplink reports frame errors. The agent lists each step: scanned the link metrics, found when the change began, read the events, compared the fabric with NetBox, checked whether recent changes made things worse, estimated the cost, then tested six possible causes with pass/fail checks and looked up the runbook. "What it costs" shows lost GPU-hours, the job's goodput against a 99.5 % target, the share of the 30-day error budget used, and the daily rate if nothing is done. Click any evidence chip to see the readings, event, runbook section or calculation behind it.
2. Press **2. Propose the fix (waits for approval)**. Draining the link is proposed, not run. Press **Try to run without approval**: it is refused and logged. Press **Approve**: it runs in the simulator. The audit log is hash-chained.
3. Press **3. Cable moved: what NetBox says**. Both uplinks of a leaf are busy and nothing is broken. The agent finds that one node's cable is on a different switch port than NetBox records, ties it to a cabling work order, and shows why the post-change error check alone did not catch it. The table at the bottom compares declared and observed state.
4. Press **4. Planned maintenance: expected?** A link goes dark, but inside an approved window that NetBox records for that cable. Result: **No action**, 0 GPU-hours lost.
5. Press **5. Show the eval**: 48 generated incidents over six causes, runbook questions, the cost estimate, reconciliation precision and recall, and a heavy-noise set where the agent escalates instead of guessing.
6. Optional: tick the box to let a free hosted model word the summary. The page names the model that answered, says when it was a small fallback model, and falls back to the rules text if the model's answer names the wrong link or invents a number.

## Why it is built this way

- **Reliability is a number, not a feeling.** Lost GPU-hours, job goodput and error-budget burn come from one small, documented cost model, so "how is the network doing" has the same answer every time.
- **Code decides, the model words.** Causes, numbers and actions come from tested detectors, the reconciler and the runbook. A model only rephrases, and its text is kept only if it names the right link and uses no number the code did not produce.
- **Declared state is checked, not trusted.** Reconciliation reports moved cables, missing or unexpected links, speed mismatches and firmware drift, and treats a link that is down inside a recorded maintenance window as expected.
- **Changes are verified.** After each change event the agent compares error counters before and after.
- **Every conclusion cites evidence**, and the eval checks that every evidence id resolves.
- **It knows when to stay quiet.** Planned work produces no action; a case no hypothesis fits produces "escalate to on-call".
- **Works offline.** No key is needed; the model switch is optional.

## Run locally

```bash
cd projects/gpu-fabric-network-monitor
./run.sh setup
./run.sh serve     # http://127.0.0.1:8097
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page (inline SVG, no build step, no database). State is in memory; the container is read-only apart from `/tmp`. `GET /health`, serves on `$PORT`.
- `generate.py`: six incident generators (optic degradation, link flapping, ECMP imbalance, firmware regression, moved cable, planned maintenance), 120 one-minute samples per link metric (optic receive power, frame errors per million, utilisation, PFC pauses per second, carrier flaps), regenerated from (scenario, seed). Seed 0 is the guided one; other seeds vary the leaf, spine, onset, size and noise. A noise-free copy of every series is kept server-side for the eval only.
- `detect.py`: baseline from the first 40 samples (median and MAD), 6-sigma threshold, shape as spike, step, drift or excursion; flap counters get a separate recurring/burst test.
- `fabric.py`, `topology.py`: a NetBox-shaped declared export (devices, cables, target firmware, a maintenance custom field) and an observed state (LLDP-style link table, running firmware). `reconcile` returns moved, missing, unexpected, speed mismatch, link down (drift), expected down (inside a window) and firmware drift. This is not a live NetBox: the data is synthetic and shaped like its API.
- `impact.py`: slowdown per link-minute is the largest of 10 % per 100 ppm of frame errors above 2 ppm (cap 80 %), 50 % per flap in a minute (cap 100 %) and (pps - 50) / 1500 for PFC pauses (cap 60 %). The slowest link on the job's paths sets the job's slowdown for that minute, since collectives are synchronous. Lost GPU-hours = sum of slowdown x job GPUs / 60. Goodput = 1 - lost / available GPU-hours. Error budget = 0.5 % of the 64-GPU fleet's hours over 30 days. The constants are illustrative and meant to be calibrated against real step times.
- `agent.py`: fixed tool sequence (alarm, link scan, change point, nearby events, NetBox reconciliation, change verification, impact, hypotheses, runbook search). Each hypothesis is a list of criteria, required or supporting, each with evidence ids; supported means every required criterion holds. Several supported hypotheses lower confidence, none gives "inconclusive".
- `retrieve.py`: BM25 over 17 runbook sections; the recommended actions come from the retrieved section, with link, leaf, firmware target and port names filled in from the incident.
- `actions.py`: propose, decide, execute with a `NotApproved` refusal; audit entries chained with SHA-256 and verified on read; state is per browser session.
- `evaluate.py`: 6 causes x 8 seeds (48 incidents), 12 runbook questions, 24 heavy-noise cases (6 x 4 seeds at 8x noise). Gate: accuracy at least 0.9, every evidence id resolves, every mutating action passes the approval gate, no action for planned maintenance, retrieval hit@1 at least 0.8, lost-GPU-hours estimate within 15 % of the same cost model on the noise-free signal (a noise-robustness check, not a check of the cost model), reconciliation precision and recall 1.0, and zero confidently wrong answers under heavy noise. The incidents are authored alongside the rules, so this is a regression guard, not a benchmark of real fabric data.
- `llm.py`: client for the shared gateway (`LLM_GATEWAY_URL`); the visitor id is forwarded, a `fallback` or `offline` tier is labelled, and a 429 (busy or limit) falls back to the rules text.
- Limits: no real SNMP, gNMI or NetBox ingestion, no persistence, no CI pipeline integration (the firmware push is a logged event); the operator identity is a placeholder.
