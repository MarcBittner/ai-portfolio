# Intake handoff desk

Turns a referral or intake note into the ticket a scheduling and billing team needs, without passing patient identifiers or clinical content to a model or to the operations system. All data is invented.

Live: https://intake-handoff-redaction-desk.demo.tanglement.ai

## Try it (about 3 minutes)

1. The routine referral is already loaded. Press **Run**. The left box is exactly what the model received: names, phone, email, address and member ID are tokens. The right box is the clinical text that was held back.
2. Press **Approve and send**. The scheduling system is deliberately unreliable (an error, then a lost response). The client retries with the same key and one appointment exists.
3. Pick **Crisis language** and run it. No model is called, the send button is off, and the note is routed to a clinician.
4. **Run the eval.** It shows misses per identifier class, including the cases the filter gets wrong today.
5. **Show usage.** Runs, sends, blocks, token cost and hours saved, with the assumptions written next to them.

Untick "use the model" to compare the model with the plain rules on the same note. The tag on the ticket always says which one answered.

## Why it is built this way

- The privacy boundary is code, applied before the model call, so a model or prompt change cannot move it.
- The model only picks from a fixed list of values. Anything else is rejected and the rule value is used.
- Nothing is sent without a person approving it, and the outbound bytes are checked one more time.
- The filter is not perfect and the page says so: the eval has a set written to break it.

## Run it

```
./run.sh setup
./run.sh serve    # http://127.0.0.1:8147
./run.sh test
./run.sh eval
```

## Technical details

Python 3.11, FastAPI, one static page, in-memory state.

| File | What it does |
|---|---|
| `clinical.py` | splits the note into sentences and withholds the clinical ones; detects crisis language |
| `redact.py` | masks email, SSN, member ID, phone, date of birth, date, address, ZIP and name with numbered tokens |
| `ticket.py` | ticket schema, rule extractor, model output validation, outbound gate |
| `pipeline.py` | boundary, then model or rules, then gate |
| `scheduler.py` | unreliable API stand-in; retry with an idempotency key |
| `usage.py` | counters, cost and time-saved estimate; the weekly history is seeded sample data |
| `evals.py`, `evalset.py` | per-class recall and clinical leaks; the core set gates a release, the hard set is reported |
| `llm.py` | client for the shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`); without it the rules answer |

API: `GET /health`, `GET /api/samples`, `POST /api/run`, `POST /api/approve`, `GET /api/eval`, `GET /api/usage`.

Limits: pattern and cue based masking misses spelled-out numbers, unusual names without a cue and clinical statements that use no clinical word. The eval sets are small and hand written, so their figures describe those notes only. A production version needs a trained de-identification model behind the same interface, and legal review of what counts as clinical.
