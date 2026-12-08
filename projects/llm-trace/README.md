# llm-trace

LLM observability in one small service: a tiny instrumented app (a prompt-templated
summarizer and a 2-step RAG answerer over a bundled synthetic corpus) emits
OpenTelemetry spans that follow the GenAI semantic conventions. A UI shows the trace
list, a span waterfall, token and cost per span, v1 vs v2 prompt comparison, and
p50 / p95 latency with cost per request. Runs fully offline with zero keys.

## What it proves

- Every model call is a span with `gen_ai.request.model`, `gen_ai.usage.input_tokens`,
  `gen_ai.usage.output_tokens`, `gen_ai.response.finish_reasons` and a duration, built
  with `opentelemetry-sdk` and a bounded in-process exporter (200 traces).
- Traces export as OTLP/JSON (`GET /traces/export`), loadable by any OTLP-aware tool.
- Prompt changes are measured, not argued: v1 vs v2 compared on latency, tokens, cost
  and token-F1 against hand-written gold answers.
- Honest offline limits: the offline model is deterministic and extractive, latency is
  **simulated** (40 ms + 0.05 ms per input token + 0.8 ms per output token) and tokens
  are **estimated** (ceil(chars / 4)). Every span says so via `llmtrace.latency_source`.
  With Ollama or a keyed provider, latency is measured and tokens come from the API.

## Run it

```
./run.sh setup && ./run.sh demo && ./run.sh test
./run.sh serve        # http://127.0.0.1:8041
./run.sh smoke        # live HTTP smoke/regression suite (or --url <deploy>)
```

## Recorded offline results

`./run.sh demo` on the bundled corpus (10 documents for the summarizer, 14 questions
for the RAG answerer), provider `offline`. Cost is the **list price** of
claude-haiku-4-5 ($1 / $5 per 1M tokens) applied to the same tokens, because the
offline engine bills nothing.

```

summarize  (n=10, provider=offline)
ver    p50 ms   p95 ms  in tok  out tok  $/req (list)  token-F1
v1      61.33    63.15    91.2     20.8      0.000195    0.4138
v2      74.92    80.03    97.7     38.2      0.000289    0.4809
v2 - v1: p50 +13.60 ms, $+0.000093/req, F1 +0.0671

rag  (n=14, provider=offline)
ver    p50 ms   p95 ms  in tok  out tok  $/req (list)  token-F1
v1     111.38   116.53   138.9     27.1      0.000274    0.5857
v2     134.00   140.79   291.6     44.2      0.000513    0.6363
v2 - v1: p50 +22.62 ms, $+0.000238/req, F1 +0.0506

all 48 traces: p50 110.35 ms, p95 136.007 ms, $0.000330/request (list price)
```

Reading it: v2 (two sentences, keep figures, three retrieved documents instead of one)
gains token-F1 on both tasks and pays for it in latency and cost. For RAG the cost
roughly doubles because the answer prompt carries three documents. The offline engine
honors the prompt cues (sentence budget, "figures"), so this measures the harness; a
real model will produce different numbers, which is the point of having the harness.

## Endpoints

| route | purpose |
|---|---|
| `POST /run` | run one request: `task` summarize / rag, `prompt_version` v1 / v2, `provider` (default offline; `auto` routes to a live model) |
| `GET /traces`, `GET /traces/{id}` | trace list with stats; one trace with its span waterfall |
| `GET /traces/export` | OTLP/JSON download (`?trace_id=` for one trace) |
| `GET /prompts` | the four prompt templates, hashes, documents and questions |
| `POST /compare` | run the whole gold set for v1 and v2 and return p50/p95, tokens, cost, F1 |
| `GET /providers`, `GET /health` | routing and pricing config (booleans, never keys); liveness |

## Span model

`llmtrace.request` (root; token, cost and latency rollups, task, prompt version)
- summarize: one `chat <model>` span.
- rag: `chat` (query rewrite to keywords), `retrieval bm25`, `chat` (answer).

Cost attributes: `llmtrace.cost.usd` (billed: zero for offline, local and `:free`
models) and `llmtrace.cost.list_usd` (same tokens at the reference list price).
Prompt text is not stored on spans, only a template hash and a 200-character output
preview.

## Provider routing

`auto`: local Ollama, then paid (Anthropic, OpenAI) when keyed, then OpenRouter free
models when keyed (`nvidia/nemotron-3.5-lightning:free`, `nvidia/nemotron-3-ultra-550b-a55b:free`,
`google/gemma-4-26b-a4b-it:free`; a 404 or 429 moves to the next), then the offline
engine. The offline engine is terminal, so a call never raises. See `.env.example`.

## Corpus and gold

`src/llmtrace/data/corpus.json`: 10 fictional documents (ferry refunds, battery
recycling, library fees, ...), a hand-written reference summary for each, and 14
questions with a gold answer sentence. All content is authored for this repo.

## Tests

Span attributes on offline runs, hand-checked cost math, token-F1 and percentile
arithmetic, router fallbacks (404 / 429 slug rotation), API behavior, security
(no key leakage, bounded inputs, clean 422s) and an opt-in live smoke suite.
