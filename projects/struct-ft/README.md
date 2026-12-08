# struct-ft

**Schema-constrained extraction with a validate-then-repair loop, plus a fine-tune dataset
builder and a before/after eval harness.** Offline and deterministic by default, zero keys.

> **Not measured:** there is no GPU in this repo and no LoRA adapter was trained. The
> numbers below come from a deterministic rule extractor with seeded fault injection that
> simulates typical LLM output errors. It is **not a language model**, and no adapter result
> is reported anywhere. The harness is built to score a real base model against a tuned
> adapter once one exists (`STRUCTFT_TUNED_MODEL`).

## What it shows

1. **Extraction with a repair loop.** Synthetic invoices, support tickets and job posts are
   extracted to a JSON Schema. Output is validated in two stages (JSON Schema, then business
   rules such as `total == sum(line items)` and `salary_min <= salary_max`). On failure the
   model gets back **only the validator's errors** (path plus message), not the document or
   schema again. Repair rounds are counted and capped at 3.
2. **Fine-tune dataset builder.** Chat-format JSONL (`system` / `user` / `assistant`) from the
   same synthetic set, a key-hashed train/eval split (a record never straddles), exact /
   same-key / near-duplicate removal, and a leakage check between splits.
3. **Eval harness.** Field-level exact match, document exact match, schema-valid rate (first
   try and final), mean repair rounds, tokens and cost, per document kind.

## Recorded offline results

Held-out split: 53 documents (19 invoices, 19 tickets, 15 job posts), produced by
`./run.sh eval` and stored in `src/structft/data/results_offline.json` (a test re-computes
them on every run).

| Configuration | Field exact | Doc exact | Valid, 1st try | Valid, final | Mean repair rounds | Tokens | Cost |
|---|---|---|---|---|---|---|---|
| offline, validate only (no repair) | 88.5% | 39.6% | 39.6% | 39.6% | 0.00 | 16,362 | $0 |
| offline, repair loop (max 3) | 99.6% | 96.2% | 39.6% | 100.0% | 0.72 | 32,758 | $0 |
| LoRA adapter | not measured | not measured | not measured | not measured | not measured | n/a | n/a |

Reading it: repair lifts the schema-valid rate from 39.6% to 100% and field accuracy by 11
points for roughly 2x the tokens. Validation includes a grounding check: a categorical value
(currency, ticket category, employment type) must appear in the source document, so a
schema-valid but wrong value is flagged and repaired instead of passing as valid. Document
accuracy stops at 96.2% because the simulated repair fixes at most two named fields per round.

Dataset (seed 7): 240 generated, 14 exact duplicates dropped, 226 kept, 173 train / 53 eval,
leakage check clean (0 exact, 0 shared-key, 0 near-duplicate).

## Run

```bash
./run.sh setup     # venv + install
./run.sh demo      # extraction traces + the eval table, offline
./run.sh serve     # UI + API on http://127.0.0.1:8042
./run.sh test      # offline pytest suite, no keys
./run.sh dataset   # rebuild train.jsonl / eval.jsonl / manifest.json
./run.sh eval      # re-run the offline eval, rewrite results_offline.json
./run.sh smoke     # live smoke tests against a started server (or --url <deploy>)
```

Endpoints: `POST /extract` (`kind`, `text`, `provider`, `max_rounds`), `GET /eval`,
`/examples`, `/schemas`, `/providers`, `/limits`, `/health`. The UI has a guided "Try this"
strip (including a document that needs two repair rounds), an Eval tab, About and Engine
Diagnostics, with dark/light themes.

## Model routing

`auto`: local Ollama if reachable, then Anthropic (`ANTHROPIC_API_KEY`), then OpenRouter free
models (`nvidia/nemotron-3.5-lightning:free`, `nvidia/nemotron-3-ultra-550b-a55b:free`,
`google/gemma-4-26b-a4b-it:free`; a 404 or 429 tries the next slug), then the deterministic
offline extractor. A call never raises.

## Evaluating a real adapter

Train a LoRA on `src/structft/data/train.jsonl` with any trainer that reads OpenAI chat JSONL,
serve base and tuned models through Ollama, then:

```python
import os
from structft import evalharness, finetune
os.environ["STRUCTFT_TUNED_MODEL"] = "my-tuned:latest"
print(evalharness.compare(finetune.load_eval_docs()))   # before = OLLAMA_MODEL, after = tuned
```

## Safety

Document text capped at 8,000 characters, request bodies at 64 KB, repair rounds at 3; unknown
kinds rejected; provider keys never appear in any response; errors are clean JSON.
`tests/test_security.py` covers these.

## Layout

`schemas.py` (JSON Schemas + business rules), `docs.py` (seeded synthetic documents),
`extract.py` (validate/repair loop), `llm.py` (router), `offline.py` (rule extractor + fault
simulation), `finetune.py` (dataset), `evalharness.py` (eval), `api.py` + `static/index.html`.
Code is copied in, never imported across projects.
