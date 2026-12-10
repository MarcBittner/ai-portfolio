# Roadside sensor gap watch

A network of roadside cameras reads passing trucks, and customers rely on that stream. When one camera goes quiet, the team has to answer three questions before the customer notices: is it broken or is the road just empty, can it be fixed from the desk, and who needs to be told. This board ranks sites by the time left before a customer sees a hole in the data, lets a model propose the response, and checks that proposal against field rules before a work order exists. All sites and numbers are invented.

Live: https://roadside-sensor-gap-watch.demo.tanglement.ai

## Try it (about three minutes)

1. The page opens on the board with the most urgent site selected: a camera with a nearly flat battery, 20 minutes before the customer sees a gap, and someone is only trying a remote reboot.
2. Press "Ask the model" (or "Use the rule planner"). Each rule shows pass or fail, with the before and after. The page says which one answered.
3. Press "Approve" on a passing response to get the work order, including the customer notice when one is needed.
4. Press 'Try "just wait" by hand'. It is blocked, and Approve returns an error.
5. Click "road closed, camera fine": the planned truck roll is flagged, because traffic vanished at the neighbouring sites too.
6. Click "nobody acting": a silent camera with no response gets a remote reboot first, because its battery and reboot history allow it.
7. Press "Run evaluation" for per-class scores of the offline paths.

## Run it

```bash
pip install -e ".[dev]"
uvicorn gapwatch.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn gapwatch.api:app   # with a model
python -m gapwatch.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **Rank by customer impact, not by alarm time.** A silent camera whose trucks are seen by the next site can wait; one with no overlap cannot.
- **Silence is not failure.** The device heartbeat and the traffic at neighbouring sites separate a dead camera from a closed road, so nobody drives hours to a working one.
- **The model never dispatches anyone.** It proposes three fields; code accepts or rejects them, and a person approves.
- **Field results feed the rules.** Every work order asks for the cause found on site.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- **Diagnosis** (`domain.py`): heartbeat lost and battery under 20% = power failure; heartbeat lost otherwise = link or software hang; heartbeat fine with neighbour traffic under 20% of normal = quiet road; fewer than 5 expected reads missed = normal lull; otherwise online but blind.
- **Rules:** a down camera needs an action; no reboot below 20% battery, after two reboots, or after one when the camera is online but blind; p1 when the customer gap is within 60 minutes and under 80% of trucks are seen elsewhere; the customer is told when the fix cannot land before the gap.
- **Change checks:** priority on a down camera cannot be lowered and a sent customer notice cannot be withdrawn.
- `kit.py`: the propose, verify, retry loop (two attempts, the second gets the rejection reasons), strict JSON parsing, and the gateway client (`LLM_GATEWAY_URL`). An unreachable gateway falls back to the rule planner and the page says so.
- The evaluation scores the offline paths (diagnosis and rules, guard, rule planner). It does not score the live model.
