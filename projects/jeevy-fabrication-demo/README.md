# jeevy-fabrication-demo: a shop-floor data line

Edge devices on eight weld stations stream current, voltage, wire feed, travel speed and shielding-gas flow to a backend. The backend validates every sample against a data contract, stores it idempotently, quarantines what it cannot trust, joins the stream to inspection results, and trains a weld-defect model that must pass a gate before it is promoted. All data is synthetic: invented stations, 100 invented jobs, 1,506 invented joints and 141,470 invented one-second samples.

Independent portfolio demo built for Jeevy Fabrication; not affiliated with Jeevy Fabrication and not their product.

## Try this (about 4 minutes)

1. **The line.** Press **Run 60 line-seconds**. Eight stations post batches over HTTP to the ingest route; every card turns Healthy.
2. **Break it.** Switch on all five faults and run again. W-03 loses its uplink and flushes late and out of order (the late counter rises, nothing is missing at the end). W-04's gateway sends every batch twice (duplicates are counted, not stored). W-02 emits 9999 A and the contract quarantines it. W-07's flowmeter drifts and the monitor flags it. W-06 is flashed with schema v2 and every sample is quarantined.
3. **Repair.** Register the `gas_cfh_to_lpm` adapter and press **Replay dead letters**. W-06's quarantined samples land in the table, converted from cubic feet per hour to litres per minute.
4. **The data.** Run EXPLAIN ANALYZE on the naive table (seq scan, 6 to 12 ms), create the two indexes, run it again (index scan, about 0.05 ms). The third query reads every row, and the page says that no index helps it.
5. **The models.** Build the dataset (hashed, reproducible), train on all three feature groups (gate passes), promote it, then drop the gas group (gate blocks: it loses to the rules baseline and fails the behavioural tests) or switch to a random split (gate blocks: 100 jobs appear on both sides).
6. **Live scoring.** Run the line with the drift on and open **Score the live line**: the champion calls healthy W-07 welds defective because the sensor lies.

## Why this fits Jeevy Fabrication

The posting is for a senior engineer to set up and monitor data streams between fabrication-shop edge devices and backend systems, and to design model training and testing workflows that use those streams. This demo is that loop end to end, on the shop floor's real failure modes:

- **Streams from the edge.** Sequence numbers per device, batches, out-of-order arrival, retries and duplicates are all handled by the primary key `(session, device, seq)` and one `INSERT ... ON CONFLICT DO NOTHING`.
- **Monitoring.** Per-device health comes from SQL: missing sequence numbers, lag, late and duplicate counts, quarantine, and a gas-flow z-score against each station's own history.
- **A changing shop floor.** A firmware update changes a unit. The contract refuses the new schema, keeps the samples with the reason, and an adapter plus replay recovers them.
- **Training and testing workflows.** A hashed, versioned dataset built in SQL; late inspection labels handled explicitly; a job-level split with a leakage block; bootstrap intervals; per-defect and per-station results; behavioural tests; a champion-challenger gate and registry.

What this does not claim: no real welding or Jeevy data, and no claim about Jeevy's systems. The defect rates come from an invented process model, so the AUC figures describe this synthetic set only. Time runs faster than real, and a simulator only hints at clock skew, on-device buffering and back-pressure.

## Where AI is used, and where tested code decides

The model is a regularised logistic regression written in NumPy (Newton iterations), chosen because 1,500 labelled joints support a transparent model with intervals better than a flexible one nobody can audit. No language model is involved. Code decides everything that matters: contract validation, idempotency, replay, the split, the dataset hash, the metrics and the promotion gate.

## Technical details

- **Ingest** (`src/shopline/contract.py`, `ingest.py`): one contract per schema version; unknown or missing fields, wrong types and out-of-range physics (`0..600 A`, `0..60 V`, ...) are quarantined in `dead_letter` with a code and a reason. A batch is one transaction: valid rows go in through `unnest(...)` arrays with `ON CONFLICT DO NOTHING RETURNING seq`, which tells the code exactly which rows were new, so duplicate and late counts are exact. Dead letters are not duplicated on resend.
- **Simulator** (`sim.py`): a separate async client with a per-session deterministic generator. It posts to `/api/ingest/{session}` over HTTP (loopback in the container, ASGI transport in tests). Faults are toggles, and replay is the same code path as first ingest.
- **History** (`seed.py`): generated with a fixed NumPy seed and loaded by `COPY`. Defects come from an explicit causal model (gas dips cause porosity, low heat input and unstable voltage cause lack of fusion, high heat and travel cause undercut) plus a per-job material-lot effect that is unrelated to the features. About 12.7% of joints are defective; the newest 7 joints have no inspection yet.
- **Features** (`features.py`): one SQL statement with a window function (`lag(volts) OVER (PARTITION BY joint_id, pass_no ORDER BY ts)`) and filtered aggregates, shared by history and live data. Heat input is `V*A/(travel*1000)` in kJ/mm.
- **Dataset and split**: SHA-256 over feature names and every row; building twice gives the same hash. Train and test are split by a hash of the job id (70/30), so no job is on both sides. The random-joint option exists only so the gate can refuse it.
- **Model and gate** (`model.py`, `registry.py`): logistic regression with L2; AUC by ranks with ties and a 200-resample bootstrap interval; recall and precision when the riskiest 20% are flagged, which matches an inspection budget. The gate needs: no job on both sides, AUC at least the champion's, recall at least 5 points above the champion's, every behavioural test, and 90% label coverage. The baseline champion is a rules score (`rules-v0`).
- **Behavioural tests**: removing gas dips never raises risk; half-percent sensor noise moves scores by under 0.02; a weld with 38% of its arc time under 10 L/min is flagged; a typical passing weld is not; tripling arc-voltage jitter raises the score.
- **Query plans** (`perf.py`): `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` five times, median reported. `samples` and `samples_naive` hold identical rows; the naive table has no secondary indexes until you create them.
- **State**: PostgreSQL 17 runs inside the container and is rebuilt on every start (history seeds in about 2 seconds). Visitors get a session cookie; their live data, datasets, runs and audit rows are keyed by it, reaped after 90 minutes. **Reset demo** clears them.
- **Front end**: one static page, vanilla JavaScript, no build step, no remote fonts or images. It works at laptop and phone width.
- **Deploy**: one container (arm64, non-root, `$PORT`, `GET /health`), see `Dockerfile`, `bin/start.sh`, `oracle.conf` and the repository's `DEPLOY.md`.

What a production version would change: a broker (MQTT or Kafka) between devices and the API, the samples table partitioned by time with retention, device authentication, and a feature store so training and serving read the same computed features.

## Run and test

```bash
docker build -t jeevy-fabrication-demo . && docker run --rm -p 8080:8080 jeevy-fabrication-demo
```

The tests need PostgreSQL (the `ci-services` file lists it):

```bash
DATABASE_URL=postgresql://postgres@localhost/postgres pip install -e ".[dev]" && pytest -q
```

They cover the line over HTTP (healthy run, dropped uplink, retries, schema break and replay, sensor glitch, drift and its effect on live scores, reset, one run at a time), the contract, the dataset hash, the gate (good candidate, missing gas features, leaky split, the champion must be beaten), scoring, the query plans, and the nine live self-checks behind the Proof tab.
