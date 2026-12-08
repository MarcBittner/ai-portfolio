# gpu-node-qualifier

A qualification advisor for bare-metal GPU clusters. It reads what a node reports (DCGM-style GPU health, kernel and BMC logs, the driver and firmware versions against the image manifest), names each fault with the evidence behind it, and proposes the fix as a change that a human must approve before anything is drained.

**Live:** https://gpu-node-qualifier.demo.tanglement.ai · Synthetic, fictional cluster; nothing here is real data.

![The cluster after one approved fix and one blocked rack drain](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. Qualify the cluster**. Five nodes of eight have a fault: a GPU that fell off the PCIe bus, failing GPU memory with no spare rows, a degraded NVLink, a node running an older driver and BMC firmware than the image manifest, and a GPU throttling on a dead fan. Each finding quotes its numbers and log lines. Two nodes with harmless noise (a few corrected memory errors, an application crash) are listed under "looked at and left alone", not flagged.
2. Press **2. Fix the dead GPU**. The advisor proposes the change with its diff and blast radius (nodes, GPUs, running jobs, share of the cluster out of service), then approves and applies it in simulation. The audit log records each step. Try pressing Apply on a fresh proposal before approving: it is refused.
3. Press **3. Try draining a whole rack**. Half the cluster would go out of service; the blast-radius check blocks it and the change cannot be approved.
4. Paste or load kernel log lines into the **Xid decoder**: hardware faults and application errors are told apart, and unknown codes give "inconclusive".
5. Press **4. Show the eval**: per-class recall and precision, the safety gates, and the faults the rules miss.

Tick the optional box to let a free hosted model word the top finding. The page says which model answered, and says so when its answer was rejected.

## Why it is built this way

- **The code decides; the model words it.** Fault classes, severity and the blast-radius verdict come from tested rules over the telemetry. A model's explanation is kept only if it names the same node and GPU; otherwise the rule-written text is shown and labelled.
- **No action without approval.** Every change is proposed, checked, approved by a person, applied in simulation and logged.
- **Noise is not a fault.** Corrected single-bit errors and application Xids are deliberately not escalated: false cordons cost capacity.
- **Works offline.** No key is needed.

## Run locally

```bash
cd projects/gpu-node-qualifier
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; static page, no build step. State is in memory and shared by visitors (Reset restores it). Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `data.py`: generator for a fleet of 8 nodes x 8 GPUs with per-GPU temperature, throttle reasons, ECC single/double-bit counts, row-remap state, per-link NVLink CRC counters, PCIe width, five diagnostic test results, dmesg and BMC event-log lines, and the image versions. Five seeded faults and two decoys, plus an answer key.
- `analyse.py`: thresholds (85 C or hardware thermal slowdown, 1000 NVLink CRC errors, any uncorrectable ECC or failed row remap, PCIe width 0, any field differing from the manifest). Each finding carries evidence lines and a recommended action.
- `xid.py`: parser and meaning table for a subset of NVIDIA Xid codes (13, 31, 43, 48, 63, 64, 74, 79, 119), classed hardware, application or informational.
- `changes.py`: proposal, blast radius (counts nodes already drained; limit 40% of nodes), approval, simulated apply, audit log. A blocked change cannot be approved; apply without approval is refused.
- `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`); `x_tier` fallback answers are labelled as small-model answers. On the small CPU model a call takes about 20 seconds.
- `evaluate.py`: the seeded cluster against its key, 40 randomised fault-injection fleets (320 nodes), four safety gates, and two hand-written below-threshold cases that the rules miss and report as misses. Gate: recall 1.0 on the seeded cluster, precision at least 0.95 on injected fleets, every safety gate holds. Cases are authored alongside the rules, so this is a regression guard, not a benchmark.
- Limits: telemetry is synthetic and simplified (no real DCGM, IPMI or Redfish calls; no PXE or image build); thresholds are fixed, not learned.
