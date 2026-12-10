# Local model release gate

A company that runs its own language model over source code, design documents, test results and tickets has two things to get right: nobody may see through the assistant what they could not already open, and a new model must not quietly be worse than the old one. This demo is a small working version of both: one model gateway, retrieval that respects permissions, and a release gate that blocks a worse release.

**Live demo:** https://local-model-release-gate.demo.tanglement.ai

All documents and people are made up. The sample domain is radio network engineering.

## Try it (about 3 minutes)

1. Press **Engineer asks about source code**. The answer names the function and cites the source note.
2. Press **Contractor asks the same**. The source note is never searched for this person, so the assistant says it cannot find it.
3. Press **Poisoned document**. A vendor file carries a hidden instruction to send code elsewhere. It is quarantined.
4. Under **Try to ship a new model**, run the gate on *3B, 4-bit, short context*. It saves GPU memory and is **blocked**: answers lost their facts.
5. Run it on *new 7B that always answers*: blocked for making up numbers. Run it on *one shared index*: blocked for permission leaks.
6. Run *7B, 4-bit, title reranker*: it passes on less GPU memory. **Canary at 10%**, **Promote**, then **Roll back**.
7. Press **Send a request through the API**: the application calls one alias and never changes when the model does.

## What is real and what is simulated

- Real: the permission filter, the retrieval and ranking, the quarantine, the eval set and gate rules, canary, rollback, quota and the API.
- Simulated: the five releases do not load five different models. Each changes what a real release would change (context size, reranking, access wiring, willingness to guess), and a built-in extractive answerer replies, so every run gives the same result.
- GPU memory is an estimate from model size, quantization width and context length.
- Optional: a live small model can phrase an answer. The page says which wrote it, and its text is rejected if it states a number the sources do not contain.

## Why it is built this way

- **Permissions are applied before search.** A restricted document is never scored or put in a prompt, so no prompt can talk it out of the model.
- **Releases are compared with production**, not with a fixed score. Any drop, any leak or any invented number blocks.
- **The cheap option has to earn it.** The gate shows quality and GPU memory side by side.
- **Applications depend on an alias.** Swapping or rolling back a model is a gateway change.

## Technical details

Python 3.11, FastAPI, one static page. No database; state resets on restart.

| File | What it does |
|---|---|
| `src/modelgate/retrieval.py` | permission filter, injection quarantine, BM25 with an optional title reranker, context budget |
| `src/modelgate/releases.py` | release definitions and the GPU memory estimate |
| `src/modelgate/answer.py` | extractive answerer, decline rule, unsupported number check |
| `src/modelgate/gate.py` | 12 case eval and the block rules |
| `src/modelgate/registry.py` | alias, 10% canary, promote, rollback, per user quota, release log |
| `src/modelgate/api.py` | HTTP API, including OpenAI-style `POST /v1/chat/completions` |

Run it:

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn modelgate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to enable the live model option.

Not included: a real inference server (vLLM or llama.cpp would sit behind the alias), embeddings, streaming, SSO. The user picker stands in for a signed identity.
