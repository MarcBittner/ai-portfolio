# gpu-npi-fleet-health

A qualification gate for new GPUs, and a health view for the ones already in production. Both compare against the same baseline, which is learned from known-good units rather than typed in by hand. When something fails it becomes a ticket with an owner, a next step and a post-mortem draft.

**Live:** https://gpu-npi-fleet-health.demo.tanglement.ai · Synthetic, fictional hardware; nothing here is real data.

![A lot qualified, with its systemic finding](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. Qualify lot A**. Twenty-four new GPUs were burned in. Each is compared with the baseline table at the top of the page. Seventeen pass, three are held for a firmware reflash (the same stale firmware on one rack, so one change rather than three tickets), two are retested (one throttling on temperature, one unstable between runs) and two fail (slow silicon, failing memory). Two GPUs deviate a little and are deliberately not flagged. The lot is accepted with holds.
2. Press **2. Open the ticket for the bad-memory GPU**. The ticket carries the class, the owner (vendor return), the evidence with the numbers, the next step and a timeline. Tick the model box first to have a free hosted model write the summary; the page says which model answered, and says so if its wording was rejected.
3. Press **3. Qualify lot B**. Eight GPUs fail, six of them in one rack. The gate does not open eight tickets: it rejects the lot and points at the rack.
4. Press **4. Scan the production fleet**. Forty GPUs, fourteen days of daily readings. One GPU is losing speed a little each day and is flagged two days before a fixed floor would have caught it. One has a burst of memory errors. A GPU with a noisy but flat reading is left alone.
5. Press **5. Show the eval**: per-class recall and precision on 40 random lots, the gates, and a case the gate lets through.

## Why it is built this way

- **"Good" is measured, not asserted.** The limits come from the spread of a reference population. A new SKU needs a new reference run, not new code.
- **The code decides; the model words it.** Classes, dispositions, owners and verdicts come from tested rules. A model's summary is kept only if it names the GPU and adds no number that is not in the evidence.
- **One cause, one ticket.** A throttling GPU is not also reported as slow. Several GPUs with the same cause become one finding about the lot or rack.
- **A trend is a detection.** Waiting for a fixed floor means finding out after the damage.
- **Works offline.** No key is needed.

## Run locally

```bash
cd projects/gpu-npi-fleet-health
./run.sh setup
./run.sh serve     # http://127.0.0.1:8032
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step; stateless (everything is generated deterministically on request). Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `data.py`: seeded generator. A golden population of 32 units, two lots of 24 GPUs with faults injected (stale firmware, slow silicon, thermal throttling, correctable and uncorrectable ECC, run-to-run instability, and two harmless decoys), and a fleet of 40 GPUs with 14 daily readings (one gradual decline, one ECC burst, one noisy decoy).
- `baseline.py`: median and MAD-based spread per metric, limit = median ± 4 spread, one-sided where only one direction is a defect, with a minimum relative spread of 0.4%. Learning refuses a reference set with mixed firmware.
- `qualify.py`: first matching cause wins (memory, then thermal, then firmware, then performance, then instability), so shortfalls explained by throttling or firmware are not double-counted. Lot verdict: `REJECT_LOT` when 3 or more hardware faults are in one rack at 50% or more, or fails plus retests reach 25%; otherwise `ACCEPT_WITH_HOLDS` or `ACCEPT`. Three or more stale-firmware GPUs become one systemic finding.
- `fleet.py`: level detector (3-day mean under the floor, or ECC over the limit), trend detector (7-day least-squares slope, flagged when it implies a drop of more than 2% and r² is above 0.6), and a replay that reports the first day each detector would have fired.
- `triage.py` / `llm.py`: tickets and the post-mortem summary. The shared free gateway is called through `LLM_GATEWAY_URL`; `x_tier` marks small-model answers, which the page labels. The reply is rejected unless it contains the GPU id and every number in it appears in the evidence, timeline or id.
- `evaluate.py`: seeded lots against their key, 40 random injected lots, five lot and fleet gates, and one case the gate passes by design. Faults and thresholds are authored together, so this is a regression guard, not a benchmark.
- Limits: no real DCGM, IPMI or Redfish; the readings are simplified; limits are fixed multiples of spread, not learned per rack.
