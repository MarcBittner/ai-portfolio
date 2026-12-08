# struct-ft Specification

## Purpose
Show reliable structured output from an LLM as a validate-then-repair loop, and the tooling
to evaluate a fine-tune against a base model, with an honest offline path.

## Requirements
- R1: JSON-Schema extraction for invoice, support ticket and job post; validation is the
  schema first, then business rules (invoice total and dates, salary range).
- R2: Repair loop: on failure send only the validation errors back; count repair rounds;
  cap at 3; `max_rounds=0` disables repair.
- R3: Routing: local Ollama, Anthropic, OpenRouter free slugs (404/429 tries the next),
  deterministic offline extractor; a call never raises.
- R4: Dataset builder: chat-format JSONL, key-hashed split, exact / same-key / near-duplicate
  removal, leakage check between splits.
- R5: Eval harness: field exact match, document exact match, schema-valid first try and
  final, mean repair rounds, tokens, cost; per kind; before/after `compare`.
- R6: No fabricated adapter results: the LoRA row is `not measured` unless a tuned model
  is configured and actually run.
- R7: API and UI: `/extract`, `/eval`, `/examples`, `/schemas`, `/providers`, `/limits`,
  `/health`; dark/light, About, Engine Diagnostics, guided "Try this" strip.
- R8: Security: 8,000-char document cap, 64 KB body cap, 3-round cap, no key echo.

## Conventions
CONV-1 offline by default; CONV-2 no secrets; CONV-3 `run.sh` entrypoint;
`tests/test_live_smoke.py` is opt-in (`STRUCT_FT_LIVE=1`), `tests/test_security.py` always runs.

## Non-goals
Training a model, GPU code, authentication, persistence.

## Dependencies
`fastapi`, `uvicorn`, `pydantic`, `jsonschema`.
