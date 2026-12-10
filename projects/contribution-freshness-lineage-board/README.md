# contribution-freshness-lineage-board

When payroll money is on its way into retirement accounts, the data platform has to answer three
questions: is it fresh, is it right to the cent, and who can see the personal parts. This demo runs
one hour of contribution events through a small pipeline, lets you break it, and shows what each
safeguard fixes.

Live: https://contribution-freshness-lineage-board.demo.tanglement.ai

![The board after a redelivered batch](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on a payroll vendor sending a batch twice. The warehouse holds more money than
   the ledger.
2. Click **Triage this run**. A model names the cause, and code accepts or rejects it against the
   data.
3. Tick **Safeguards on**. The repeats are ignored and the totals match to the cent.
4. Pick **Month-end** with safeguards off, then on. The loader falls behind its five minute
   promise, then keeps up by adding tasks. The extra task-minutes are the price.
5. Pick **Upstream adds a beneficiary SSN column**. Without safeguards, three consumers read it in
   clear text. With them, it stops at ingest.
6. Ask the AI agent for participants and their SSN, then ask it to delete rows.

## Why it is built this way

- Delivery is at least once. A crash between writing and saving the loader's position repeats a
  batch, so writes are keyed on the event id.
- Scaling follows the backlog, with a ceiling, because a surge shows up there before anywhere else.
- A column nobody has classified is treated as sensitive until someone says otherwise.
- The model never decides what is true. It proposes a cause or picks one of three read-only
  queries; code verifies the cause and applies the masking.
- If no model is reachable, the page says so and rules answer instead.

## Limits

All data is synthetic. The pipeline is simulated in memory, one step per minute: there is no real
queue, warehouse or autoscaler behind it. Masking tokens are illustrative, not cryptographic.

## Technical details

- Python 3.11, FastAPI, one static page. No database; every run is recomputed from a fixed seed.
- `pipeline.py`: event log, loader with offset and idempotent write, backlog-based task count
  (1 to 6), freshness per dataset.
- `lineage.py`: column classes, per-consumer treatment, hold-at-ingest for unclassified columns.
- `agent.py`: model triage checked against measured findings; a closed tool list for questions.
- `./run.sh` builds and serves on port 8080. Tests: `pip install -e .[dev] && pytest -q`.
  `LLM_GATEWAY_URL` points at an OpenAI-compatible gateway.
