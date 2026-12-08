# llm-trace — Specification

## Goal
Show LLM observability end to end with zero paid accounts: OpenTelemetry GenAI spans,
token and cost accounting, prompt-version comparison, latency percentiles.

## Requirements
- R1: each model call emits a span with `gen_ai.request.model`,
  `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`,
  `gen_ai.response.finish_reasons`, duration (offline: simulated and labelled).
- R2: summarizer and 2-step RAG answerer (rewrite, BM25 retrieval, answer), prompt
  templates v1/v2.
- R3: cost = tokens x list price; billed cost zero for offline/local/free models, list
  cost shown at a reference model so runs are comparable.
- R4: /run /traces /traces/{id} /prompts /compare /providers /health and an OTLP/JSON export.
- R5: quality is token-F1 against bundled gold; offline results are deterministic.
- R6: routing local Ollama, paid, OpenRouter free slugs (404/429 tries next), offline.
- CONV-1..5 apply; no secrets; prompt text is not recorded on spans.

## Non-goals
Sampling, persistence beyond the 200-trace in-memory ring, live OTLP push to a collector.
