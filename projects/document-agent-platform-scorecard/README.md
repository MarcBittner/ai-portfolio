# Platform scorecard for a document agent pipeline

AI agents read contracts, invoices and purchase orders and write what they find into one graph of spend. This is the platform engineer's view of that pipeline: whether it is fresh, whether it is correct, what each document costs, and what to change when it is not.

**Live:** https://document-agent-platform-scorecard.demo.tanglement.ai. All data is synthetic.

![Scorecard](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **The bill jumps, nothing errors**. Every run succeeds, yet the cost objective is burning.
2. Press **Diagnose**. The cause is a prompt release, with the evidence listed. Tick the box to let a model word the note.
3. Press **Approve and apply** with the name empty: it is refused. Type a name and approve, then compare the two columns.
4. Pick **Savings numbers look too good**. Redelivered queue messages were written twice, so the product is reporting savings that do not exist. An idempotency key fixes it.
5. Pick **A customer uploads their whole archive** to see the queue grow and the worker count it would take.
6. Click a run in section 3 to follow one document through every step, then **Run the eval**.

## Why it is built this way

- **Data integrity is an objective, like uptime.** A duplicate write raises no error, but a customer would act on the wrong figure.
- **Cost per document is an objective too.** A prompt change can triple spend while every request succeeds.
- **One trace per document.** Queue receive, parse, model call, price match and graph write, each with its own time and attributes.
- **Code decides, the model words.** Causes and numbers come from tested code. A model's note is thrown away if it states a number the evidence does not contain.
- **A person approves every change.** Rollbacks and scaling are proposed, signed, applied in the simulator and logged.

## Run it

```bash
cd projects/document-agent-platform-scorecard
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
uvicorn docplatform.api:app --port 8080
pytest -q
python -m docplatform.evaluate
```

## Technical details

| Part | What it does | What it stands in for |
|---|---|---|
| `pipeline.py` | Seeded simulation of one hour: change feed, queue with delivery counts, worker pool, four agent steps | Change data capture, a message queue such as Azure Service Bus, a distributed worker pool such as Ray |
| `scorecard.py` | Four objectives with burn rates, diagnosis rules, one proposed change per cause, capacity arithmetic | SLO and alerting rules in a monitoring system |
| `note.py` | Optional model-worded incident note, checked for cited evidence and invented numbers | LLM monitoring and output checks |
| `evaluate.py` | 60 seeded hours, scored per failure class, exits non-zero if the gate fails | A regression gate in CI |
| `api.py` | FastAPI app, approval gate, audit list, Prometheus-style `/metrics` | The internal platform service |

Limits: nothing here talks to a real cloud, queue or cluster. Spans are built in the shape of OpenTelemetry spans but are not exported to a collector. Prices are illustrative. The eval measures the rules against this simulator only.

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to enable the model note. Without it, code writes the note and the page says so.
