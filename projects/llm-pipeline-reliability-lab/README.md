# llm-pipeline-reliability-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

An LLM feature that has to keep working when the model does not: an intake pipeline turns a free-text IT or HR request into a validated ticket (category, priority, the employee it is about). The page shows the guards around the model call, measures them on 24 labelled requests, and puts a prompt change through a regression gate before it can go live.

**Live:** https://llm-pipeline-reliability-lab-demo.tanglement.ai (all data is made up).

## Try it in three minutes

1. **One request.** Pick a sample and press *Run* with the *naive* pipeline, then *resilient*. The trace lists every model call, what the validator said and what the directory lookup returned.
2. **Break the model.** Tick *primary model is down* and run again. The retries time out, the circuit breaker opens, the cheaper fallback model answers and the page says so.
3. **Measure the guards.** In section 2 press *Run all three*. The naive pipeline ships invalid or wrong tickets silently; validation and retries remove them; the fallback and breaker keep latency and calls bounded in an outage.
4. **Gate a prompt change.** In section 3 run the gate for v2 (passes) and v3 (blocked: it is shorter and cheaper, and the security category loses its recall). Use *Edit a copy* to change the keyword lists and watch the result move.
5. **Live model.** Section 4 sends the same request to a real model; the answer goes through the same validator and the page names the tier that answered.

## Why it is built this way

- **Output is untrusted until validated.** The model's text is parsed (with a lenient mode for JSON wrapped in prose), checked against the category and priority enums, and the employee is verified with a directory tool. A hallucinated employee is rejected, not shipped.
- **Retries are targeted.** A failed attempt is retried with the validation error in a repair prompt; the primary model is retried twice, then the fallback.
- **A failing dependency is cut off.** After three exhausted requests the breaker skips the primary for the next four, so an outage costs a few seconds, not a timeout per request.
- **Evaluation is the same code in CI and in the page.** `plrl-gate v3` prints the report and exits 1 when blocked. The gate checks an accuracy floor, drop against production, per-category recall, valid-output rate, p95 latency and cost.
- **Offline models, honest labels.** The two models are deterministic stand-ins whose faults are a function of the case and the attempt, so a regression in the pipeline code shows up as a changed number rather than noise. The primary reads its category rules from the prompt text, so editing the prompt changes behaviour. The live check is a spot check next to them, never the gate's input.

```bash
pip install -e ".[dev]"
plrl-gate v3          # exit 1, with reasons
pytest -q
uvicorn plrl.api:app --port 8080
```

## Technical details

Python 3.11, FastAPI, pydantic, no database; all state is in memory. `pipeline.py` (parse, validate, tool check, retry, fallback, breaker, spans), `model.py` (fault injection), `evals.py` (metrics, comparison, gate, CLI), `live.py` (gateway spot check via `LLM_GATEWAY_URL`). Endpoints: `GET /health`, `GET /api/state`, `POST /api/run`, `/api/eval`, `/api/gate`, `/api/live`.
