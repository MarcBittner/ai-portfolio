# Claims checked for the README

- "Model calls are recorded as spans." | src/llmtrace/pipeline.py:40 | guided tour, then the waterfall of a question showed two chat spans and one retrieval span
- "A question makes two calls, one to turn it into search words and one to answer, with a search step between them." | src/llmtrace/pipeline.py:155 | POST /run task rag; spans rewrite, retrieve, answer
- "Each call records model, tokens, finish reason, latency and cost, under GenAI convention names plus a few of the app's own." | src/llmtrace/pipeline.py:45 | GET /traces/{id} on a run
- "The limit: a failed provider try gets no span of its own, and a live reply with no text can break the request." | src/llmtrace/pipeline.py:60 | span attributes of the rewrite call showed an empty hash and a preview
- "A step's latency says where it came from." | src/llmtrace/pipeline.py:64 | span attributes showed llmtrace.latency_source simulated
- "A real provider's call is timed and marked \"measured\"." | src/llmtrace/llm.py:230 | not run with a real provider; read in the code
- "The limit: the search step is marked simulated even then." | src/llmtrace/pipeline.py:90 | read retrieve(); attributes of a chat span have no token source field
- "A prompt change is scored, not argued." | src/llmtrace/pipeline.py:225 | ./run.sh demo printed F1 per version
- "It runs with no key." | src/llmtrace/llm.py:145 | tour in the browser with LLM_MODE=offline and no keys
- "The billed cost uses a table with two models; a model outside it shows as zero." | src/llmtrace/pricing.py:3 | read cost_usd()
- "A request to `POST /run` or `POST /compare` with `\"provider\": \"auto\"` can reach Ollama or a paid key, and neither route asks who is calling, so do not expose a server with keys set." | src/llmtrace/api.py:61 | read the routes; no dependency or auth check
- "There is no live demo: run it on your own machine with the commands under Run it." | README.md:14 | scripts/not-live-demos.txt lists llm-trace; the address answered 404

## Not run
- Runs against Ollama, Anthropic, OpenAI or OpenRouter: no keys used.

## Pictures
- pending

## Unsure
- none
