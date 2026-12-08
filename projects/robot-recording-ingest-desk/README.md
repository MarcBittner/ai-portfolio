# robot-recording-ingest-desk

The first week of getting a robotics team's data into a time-series viewer, as a tool. A customer sends five messy exports from one mobile robot: arm joints (CSV), IMU (nested JSON lines), a camera index (CSV), lidar scans (JSON) and wheel odometry (CSV). The desk profiles each stream, finds what will break an import, plans how to log everything on one timeline, dry-runs the plan, and drafts the questions to ask the customer.

**Live:** https://robot-recording-ingest-desk.demo.tanglement.ai. The data is synthetic (one fictional robot, faults planted on purpose).

## Try it in three minutes

1. Press **Analyze customer bundle**. Each stream card shows its timestamp column, unit, rate and findings: a 300 ms gap and five blank cells (arm), three out-of-order samples and one 187 m/s² spike (IMU), a column called `stamp_ms` that holds seconds plus two repeated frames (camera), three short scans (lidar), and a clock that counts from boot with no wall-clock anchor (odometry).
2. Odometry is **blocked**: nothing in the file says when the robot booted. Press **Assume odometry starts with the arm log**. It is unblocked and marked ASSUMED, because that is a guess to confirm with the customer.
3. Read the **logging plan** (entity path, archetype and meaning per column, plus the fixes applied), the **generated script**, and the **dry run**: rows in, rows logged, duplicates dropped, samples reordered, blanks skipped.
4. Press **Draft discovery questions**. The model drafts one question per top finding. Code checks it is a short question that names the stream; otherwise the template question stays and the page says why. The page also says which tier answered (free model, small CPU model, offline).
5. **Back to the product team** rolls the findings up by kind and stream: what keeps recurring across customers.
6. Press **Run eval**, or paste your own CSV, JSONL or JSON file.

## Why it is built this way

- Code decides, the model reads. Units, rates, gaps, duplicates and ordering come from tested code. The model only labels a column the rules cannot place (one word from a fixed list) and phrases a question; both answers are checked and thrown away if they fail.
- The plan is data. The same structure drives the table, the script and the dry run, so they cannot disagree.
- Guesses are labelled. A clock anchor that is assumed says ASSUMED. A column with no meaning stays unmapped.
- Faults are handled by a stated policy (sort, drop repeats, skip blanks, keep and flag spikes), not silently.
- The page, the tests and the eval run with no model at all.

## Run it

```bash
cd projects/robot-recording-ingest-desk
pip install -e ".[dev]"
uvicorn ingestdesk.api:app --port 8060      # open http://127.0.0.1:8060
pytest -q
python -m ingestdesk.evaluate               # exit 1 if a gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

- Python 3.11, FastAPI, stdlib parsing (csv, json, datetime), one static page, no database and no state between requests. Container: non-root, `$PORT`, `GET /health`, 192 MB.
- `profile.py`: parses `.csv`, `.jsonl` and `.json`, flattens nested objects (`accel.x`), picks the timestamp column by name and value, and decides the unit from magnitude (>=1e17 ns, >=1e14 us, >=1e11 ms, >=1e8 s; below that the clock is boot-relative and the unit comes from the name suffix). A name that disagrees with the magnitude is reported, not trusted. Gap = more than 3.5 median intervals; spike = more than 8 robust sigmas (median/MAD) on columns of 50 rows or more.
- `plan.py`: entity paths `/robot/<kind>/<column>`, one `time` timeline in nanoseconds, archetypes `Scalars`, `Points2D`, `EncodedImage`. `script()` emits Rerun Python SDK calls (`rr.set_time`, `rr.log`) with names passed through `repr` after sanitising, then `ast.parse`s the result. It is generated text and is not run against the real SDK. `dry_run()` interprets the plan against a stub recorder and fails a stream if any path's timestamps go backwards.
- `llm.py`: two gateway calls at temperature 0 (column meaning, 6 tokens; question, 50 tokens). The guided path's requests are fixed, so they are served from the gateway cache after the first call (`python -m ingestdesk.prewarm`).
- Eval: 12 timestamp-unit cases, 7 anomaly cases and 11 column-name cases, hand-written. One planted gap of two samples is below the gap threshold and is deliberately missed (anomaly recall 0.75 against a 0.75 gate). Treat the numbers as a regression gate, not as accuracy on real recordings.
- Not covered: binary formats (MCAP, ROS bags, `.rrd`), image decoding, multi-gigabyte files (the page caps a request at 400 KB and 20,000 rows per file), and any real clock synchronisation beyond a declared anchor.
