# facility-telemetry-copilot

An operations copilot for a data-centre site that is being commissioned and run. It reads the equipment manuals and the live readings together, works out why a unit is out of range, shows the evidence it used, and proposes the fix. Nothing it proposes runs until a person approves it.

**Live:** https://facility-telemetry-copilot.demo.tanglement.ai (open it on a phone too; the page is built for a narrow screen). All equipment and readings are synthetic and fictional.

## Try this (about 3 minutes)

1. Press **1. Investigate the CDU alarm**. A cooling unit has low pressure. The agent lists what it did, step by step: scanned the readings, found when the change began, read the event log, tested six possible causes with pass/fail checks, and looked up the manual. It finds a pump speed setpoint changed during a commissioning step, and quotes the manual section. Click any evidence chip to see the exact readings, event or manual text behind it.
2. Press **2. Propose the fix (waits for approval)**. The fix is proposed, not run. Press **Try to run without approval** and it is refused and logged. Press **Approve** and it runs in the simulator. The audit log below is hash-chained.
3. Press **3. Generator alarm: expected?** The alarm falls inside an approved load-bank test and inside the manual's expected range, so the answer is **No action**.
4. Press **4. Rack sensor spike**. One sample jumps 40 C in a minute while the neighbouring sensors, power and cooling do not move: a sensor fault, **No action**.
5. Press **5. Show the eval**: 48 generated incidents across six causes, per-cause scores, the gate, and the ones it gets wrong. Chiller fouling is a slow drift buried in noise; in 3 of 8 cases the agent says "inconclusive, escalate" instead of guessing.
6. Open **Ask the manual** to search the manuals directly.

Tick the optional box to let a free hosted model word the summary. The page says which model answered, and says so when its answer was rejected because it named the wrong unit or invented a number.

## Why it is built this way

- **Code decides, the model words.** The cause, the numbers and the recommended actions come from tested detectors and the manual. A model only rephrases, and its text is kept only if it names the right equipment and uses no number the code did not produce.
- **Every conclusion cites its evidence.** Evidence ids resolve to the reading slice, the log event or the manual section; the eval checks that every one does.
- **Actions are gated.** Anything that changes plant state is proposed, approved by a person, simulated and written to a hash-chained log. Read-only checks need no approval.
- **It knows when to stay quiet.** Expected alarms during planned work and single-sample sensor glitches produce no action; a case no hypothesis fits produces "escalate".
- **Works offline.** No key is needed; the model switch is optional.

## Run locally

```bash
cd projects/facility-telemetry-copilot
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page (inline SVG charts, no build step, no database). State is in memory; the container is read-only apart from `/tmp`. `GET /health`, serves on `$PORT`.
- `generate.py`: six incident generators (setpoint change, UPS capacity saturation, upstream chiller trip, load-bank test, sensor spike, condenser fouling), 120 one-minute samples per tag, regenerated from (scenario, seed); seed 0 is the guided one, other seeds vary onset, size and noise.
- `detect.py`: baseline from the first 40 samples (median and MAD), 6-sigma threshold, shape as spike, step, drift or excursion, onset and size.
- `agent.py`: fixed tool sequence (alarm, tag scan, change point, nearby events, hypotheses, manual search). Each hypothesis is a list of criteria, required or supporting, each with its evidence ids. A hypothesis is supported when all required criteria hold; ties and several supported hypotheses lower confidence. None supported gives "inconclusive".
- `retrieve.py`: BM25 over 22 manual sections (title weighted); the recommended actions come from the retrieved section, not from the cause label.
- `actions.py`: propose, decide, execute with an `NotApproved` refusal; audit entries chained with SHA-256 and verified on read; state is per browser session.
- `evaluate.py`: 6 causes x 8 seeds (48 incidents), 12 manual questions. Gate: accuracy at least 0.9, every evidence id resolves, every mutating action passes the approval gate, no action for the two no-action causes, retrieval hit@1 at least 0.8. The incidents are authored alongside the rules, so this is a regression guard, not a benchmark of real plant data.
- `llm.py`: client for the shared gateway (`LLM_GATEWAY_URL`); the visitor id is forwarded, and a `fallback` or `offline` tier is labelled as a small-model or rules answer.
- Limits: no real protocol ingestion (BACnet, Modbus, MQTT) and no persistence; the operator identity is a placeholder.
