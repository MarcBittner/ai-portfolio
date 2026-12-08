# agent-evals — Specification

Agent trajectory evaluation bench: scores a small ReAct agent on task success,
trajectory quality, cost, latency and pass^k, across configurations, with a per-task
diff against the gold path.

## Requirements
- Fully offline with zero keys (CONV-1). The `llm` planner falls back to a seeded
  stand-in and every result states which planner ran.
- 30 bundled tasks; each has a gold tool path (executed at import, so gold
  observations are true) and a final-answer checker.
- Metrics are pure functions with hand-computed unit tests (`tests/test_metrics.py`).
- LLM routing: local Ollama, then Anthropic, then free OpenRouter (slugs
  nvidia/nemotron-3.5-lightning:free, nvidia/nemotron-3-ultra-550b-a55b:free,
  google/gemma-4-26b-a4b-it:free; 404/429 tries the next), then offline.
- Endpoints: /suite /run /compare /providers /health (+ /findings /default-configs).
- Live smoke suite (CONV-5) gated by `AGENT_EVALS_LIVE=1`.

## Decisions
- Matching of calls to gold is by tool + observation, any order (robust to argument spelling).
- pass^k uses the combinatorial estimator; with n = k it is "all k runs passed".
- Budget semantics: `max_steps` bounds tool calls; the agent may still emit a final
  answer after the last call.
- Cost uses chars/4 token estimates for every planner so configs stay comparable.
