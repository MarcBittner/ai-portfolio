# Ground pass scheduling service

Several satellite missions share a few ground antennas. This service takes a downlink request written in plain words, turns it into a checked plan of antenna passes, books it after a person approves, and releases the data only once every segment has arrived.

Live: https://ground-pass-scheduling-service.demo.tanglement.ai

All satellites, missions and passes are made up.

![The planner with a proposed plan and a finished downlink](docs/screenshot.png)

## Try it (about three minutes)

1. Press **Plan contacts** on the sample request. You get the passes that carry the data, and the reason each other pass was left out.
2. Press **Approve and book**, then **Run the downlink**. Some segments are lost on the way; they are sent again, and the checksum is verified before release.
3. Press **Second mission, shared antenna**. The other mission cannot take the antenna time you just booked, and is not told who holds it.
4. Press **Try another mission's satellite**. The request is refused with the same answer a made-up satellite gets.
5. Press **Too much data**. The service says how much is short and books nothing.

## Why it is built this way

- **The model reads, code decides.** The language model only turns a sentence into fields. Each field must match what the sentence says, or it is replaced and the correction is shown. Scheduling, permissions and delivery are ordinary tested code.
- **Tenants are separated at the API.** Each mission has its own key. Plans, bookings and the audit trail are visible only to their owner. Antenna conflicts are checked across everyone.
- **Nothing is booked without approval,** and a plan that went stale while waiting is refused instead of double-booking.
- **Incomplete data is held,** never handed over as if it were whole.

## Run it

```
pip install -e '.[dev]'
uvicorn passsvc.api:app --reload
pytest -q
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the model. Without it the built-in rules read requests, and the page says so.

## Technical details

- Python 3.11, FastAPI, Pydantic. One small container with a `/health` endpoint; OpenAPI reference at `/docs`.
- State is an in-memory SQLite database per visitor, so each visitor starts clean. A deployed version would use PostgreSQL with row-level security on the mission column; this demo filters in the query layer.
- Planner (`scheduler.py`): drops passes on the wrong band, past the deadline or on a booked antenna; urgent requests take the earliest passes, routine ones the fewest; 10% link capacity is reserved for retransmission.
- Delivery (`transport.py`): 200 numbered segments with a fixed, repeatable loss pattern, gap ranges, retransmission and a SHA-256 check over the whole file. The radio link is simulated.
- Evaluation (`evaluation.py`, `GET /api/eval`): labelled requests in six classes (complete, urgent, cannot fit, missing detail, other tenant, injection), run through the rules reader and planner. It measures those, not the model.
- The demo keys are shown on the page on purpose. They stand in for real authentication.
