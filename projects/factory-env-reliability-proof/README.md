# Factory environment reliability proof

A hardware maker runs its factory floor on a dedicated, isolated cloud environment. The contract promises uptime,
speed, recovery and fresh data. This page proves, month by month, whether each promise was kept, and writes the
report the customer would read.

Live: https://factory-env-reliability-proof.demo.tanglement.ai

All data is made up. No cloud account, database or pipeline is touched.

## Try it (about 3 minutes)

1. **A quiet month** is open. Every promise is met. Below the table, two events did not count as downtime: an
   announced upgrade, and a failure only one outside probe could see.
2. **An availability zone failed.** Still met, with part of the downtime budget spent. Add a 20 minute outage under
   "Change the conditions", press **Grade again**, and availability is missed.
3. **Search got slow and the pipeline fell behind.** Uptime is perfect and two promises are still missed.
4. **Perfect uptime, recovery never proven.** The restore was fast, but the test is 74 days old and nobody checked
   the data, so recovery time and data loss are marked *not proven*, not met.
5. Press **Write the monthly report**. A model drafts it. If the draft leaves out a miss or quotes a number nobody
   measured, you see the draft held back with the reasons, and a code-written report instead.
6. Press **Run the eval**.

## Why it is built this way

- Downtime is what customers can see, so it is measured from outside, and two of three probe regions must agree.
- A recovery target that has not been tested recently is a hope. It gets its own result, separate from met and missed.
- A report that goes to a customer cannot be allowed to round a miss away, so the model writes and code decides.

## Run it

```bash
pip install -e '.[dev]'
uvicorn proof.api:app --port 8080
pytest -q && python -m proof.evaluate
```

## Technical details

- Python 3.11, FastAPI, one static page, no database.
- `src/proof/world.py` holds the commitments and four months of synthetic measurements; `measure.py` grades them;
  `report.py` holds the model prompt and the check; `evaluate.py` holds hand-written expected results.
- Availability: 30-day month, 99.9% target (43.2 minutes of downtime), announced maintenance excluded, probe quorum
  of two of three. The percentage is truncated to three decimals so a miss never displays as the target.
- Latency percentiles are given per month in the sample data; they are not computed from raw requests.
- Model access: set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway. Without it, code writes the report and the
  page says so.
- The check compares numbers, requires each missed or unproven item to be named, and rejects "all met" wording. It
  does not catch every wrong sentence.
