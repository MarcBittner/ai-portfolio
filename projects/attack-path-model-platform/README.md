# attack-path-model-platform

A small machine-learning platform for one job: scoring which routes through a network an attacker
is likely to use. It covers the path from raw findings to a served score, and the checks that stop
a bad model or bad data from reaching the people who act on the scores. All data is synthetic.

Live: https://attack-path-model-platform.demo.tanglement.ai

## Try it (about three minutes)

1. **Classify an asset.** Pick a sample. The nearest labelled assets are retrieved, a language
   model names the type, and code accepts the answer only if the example it cites agrees.
   "A hard one" is where the model can beat a plain neighbour vote; "Not an asset" shows it
   declining to guess.
2. **Run the release gates.** v3 has the best offline score and is blocked: it learned from values
   that did not exist yet on the day it was scoring.
3. **Canary v2, then force v3.** v2 holds up on live outcomes. v3 is rolled back.
4. **Run tonight's batch.** "Scanner upgrade" and "Collector stopped" are quarantined before any
   score is published. "New cloud account" is a real change, so it publishes. The model says which
   change caused each alert, and a cause that does not concern the broken feed is rejected.
5. **Show the eval.** Per-class results, search recall and the drift cases.

## Why it is built this way

- **The model proposes, code decides.** Publishing, releasing and rolling back are plain rules with
  tests. The language model classifies and explains, and its answers are checked.
- **Evaluate the way you serve.** A model is judged on the features it would really have had.
- **A broken feed and a changed world look alike in a drift chart.** Range and freshness contracts
  separate them.
- **Say who answered.** If the model is a small fallback, or unavailable, the page says so.

## Run it

```bash
pip install -e '.[dev]'
./run.sh                                   # http://localhost:8080
pytest -q
python -m attack_path_platform.evaluate    # exits non-zero on a regression
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to turn the model on. Without it every
screen still works on the deterministic path.

## Technical details

| Piece | Module | What it does |
|---|---|---|
| Feature schema and join | `features.py` | Range, freshness and owner per feature; point-in-time as-of join; PSI drift |
| Training and registry | `model.py` | Seeded logistic regression; data hash, parameters and artifact hash per version |
| Release gate | `model.py` | Replay AUC at least 0.80, offline-to-replay gap at most 0.03, Brier at most 0.19 |
| Serving | `serving.py` | Hash-bucketed canary, shadow comparison, rollback above +0.02 Brier |
| Batched scoring | `platform.py` | Quarantine on a broken range or freshness contract |
| Embeddings and search | `embed.py` | Hashed word and bigram vectors; inverted-file index with recall@5 against exact search |
| Model calls | `ai.py`, `llm.py` | Schema, citation and change-id checks; deterministic fallback |
| API | `web.py` | FastAPI: `/api/classify`, `/api/score`, `/api/canary`, `/api/nightly/{name}`, `/api/triage/{name}`, `/api/eval` |

Deliberate limits: the model is a logistic regression written in plain Python, so the platform
behaviour is the thing on show, not a training framework. There is no distributed compute, GPU
scheduling or persistent store. The embeddings are lexical, not learned. The registry is rebuilt
in memory at start from a fixed seed.
