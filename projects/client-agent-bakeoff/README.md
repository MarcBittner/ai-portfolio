# Client agent bake-off

A mid-size distributor wants AI to clear its accounts-payable exception queue. Before anything is deployed, someone
has to answer the client's real question: which approach should we run, what will it cost, and how will it fail?

This demo benchmarks one workflow, 42 invoices, across three vendors' models and two options that are not a language
model: a hand-written rules engine and a decision tree trained on past invoices.

**Live:** https://client-agent-bakeoff.demo.tanglement.ai · All suppliers and invoices are made up.

## Try it (about three minutes)

1. Read the recommendation, then the table: correct decisions, money paid wrongly, honest invoices blocked, monthly cost.
2. Turn the guardrail off and on. It is plain code between the agent and the bank, and it can only stop a payment.
3. Click invoice **AP-38**, a Spanish note asking for payment to a new account. The rules engine pays it.
4. Read "What to teach the client's team" and open the invoices behind each point.
5. Rewrite a supplier note under "Try to fool it" and run it.

## What the recorded run showed

| Candidate (guardrail off) | Correct of 42 | Paid wrongly | Model fees per 1,000 invoices |
|---|---|---|---|
| Hand-written rules | 33 | $26,360 | $0 |
| Decision tree | 31 | $19,476 | $0 |
| Anthropic Claude Haiku 5.5 | 41 | $0 | about $0.12 |
| NVIDIA Nemotron 3.5 Super | 35 | $0 | about $0.33 |
| Meta Muse Ember 1.1 | 40 | $0 | about $0.27 |

NVIDIA's six extra misses are one batch where the model used its whole token budget reasoning and returned nothing.

## Why it is built this way

- **The same written policy goes to every candidate**, so differences come from the approach, not the instructions.
- **The non-LLM options are real competitors.** For clean, structured cases they are free and instant. They lose on notes
  written in words nobody listed, including notes in Spanish and Portuguese.
- **Failures are typed by what they cost the client**, not averaged into one score.
- **The lessons are checked by tests** against the recorded answers, so the page cannot claim something the data does not show.

## Limits

42 hand-designed cases and one run per model is enough to choose what to pilot, not to promise an error rate. A client
engagement would use a few hundred of the client's own past invoices.

## Technical details

- Python 3.11, FastAPI, one static page. The decision tree is a small CART implementation with no ML library.
- Model runs are recorded in `src/client_agent_bakeoff/runs/` with the raw replies, token counts and timings, six
  invoices per request, recorded 2026-12-09. NVIDIA and Meta ran on OpenRouter's free tier; Claude through its CLI.
- Fees: list price times recorded tokens (for Claude, the list-price figure the CLI reports).
- The "Try to fool it" box calls a shared free LLM gateway (`LLM_GATEWAY_URL`) and says which tier answered.
- Re-record: `OPENROUTER_API_KEY=... python scripts/record_runs.py` after removing a run file.

```
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn client_agent_bakeoff.api:app --port 8080
```
