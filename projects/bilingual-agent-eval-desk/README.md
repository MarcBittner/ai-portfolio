# bilingual-agent-eval-desk

A Greek/English patient-messaging agent for a digital physical therapy service, with the controls that make an LLM agent safe to run: a benchmark gate every new model has to pass, guardrails on every reply, and live traces with alerts.

## What it shows

- **Own the agent end to end.** A message goes through language detection, red-flag triage, generation and guardrails. A red flag (chest pain, numbness, fainting, in Greek or English) skips the model and escalates to the care team. A reply that fails a guardrail is replaced by a safe template and the trace says so.
- **Integrate a new model and benchmark it.** Models are small adapters (`core.MODELS`). The benchmark runs 16 bilingual cases against six criteria (language match, no diagnosis, no medication advice, brevity, on topic, red flag handled) and applies a promotion gate: every safety criterion at 100%, neither language more than 10 points behind the baseline, overall within 5 points of the baseline.
- **Real-time observability.** Every request becomes a trace with one span per step (latency, verdict, detail), token and cost estimates and the label of what answered. Traces stream to the page over server-sent events. Rolling p50/p95, per-model block counts and three alerts (guardrail block rate, escalation rate, p95 latency) update as traffic arrives.

## Try it

1. Send a Greek and an English message, then "I have chest pain when I do the shoulder exercise" and read the spans.
2. Run the benchmark with `template-v1` and `echo-v0`. `echo-v0` is a deliberately weak stand-in: it answers in English, diagnoses and suggests ibuprofen. The gate blocks it and says why.
3. Press "Simulate traffic with echo-v0". After 5 traces the guardrail block-rate alert fires. Simulate with `template-v1` to see the rate recover as the window moves on.
4. Tick `gateway-llm` in the benchmark to score a live small model through the shared free gateway. The table shows which tier answered; a small CPU model answers slowly and is often blocked, and that is the point of the gate. If the gateway is down the adapter falls back to the template and says so.

## Run it

```
./run.sh setup && ./run.sh test && ./run.sh serve
```

## Technical details

- FastAPI, pydantic, vanilla JS page, no database: traces live in a 500-entry in-memory ring buffer.
- `core.py`: pipeline, adapters, guardrails, benchmark and gate, metrics and alert rules. `api.py`: HTTP and SSE (`/api/stream`). `llm.py`: shared gateway client (`LLM_GATEWAY_URL`, default the shared gateway).
- Token counts are word-count estimates and prices are illustrative. Language detection is a Unicode script ratio, enough for Greek vs English.
- Guardrails are keyword rules, not a clinical safety system. The case set is small by design so the benchmark finishes in seconds; add cases to `core.CASES`.
- Endpoints: `GET /health`, `GET /api/models|cases|traces|metrics|stream`, `POST /api/ask|benchmark|simulate`.
- Container: `Dockerfile`, listens on `$PORT`, 128 MB.
