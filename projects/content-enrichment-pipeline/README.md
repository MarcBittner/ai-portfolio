# content-enrichment-pipeline

A small headless content system with an AI step in the middle. Editors save a draft. The save sends a webhook. A pipeline fills in what is missing (tags, a summary, an SEO title), shows who wrote each field, previews the same document as a web page, an email and a social post, and publishes only when a gate says the draft is clean and an editor approves. A delivery API serves the published copy and nothing else.

**Live:** https://content-enrichment-pipeline.demo.tanglement.ai. All content is synthetic (a made-up trail-gear shop).

## Try it in three minutes

1. Pick **Meet the Ridgeline** and press **Save draft (fires webhook)**. The webhook log shows the event, then each field the pipeline wrote and where it came from: keyword rules, the model, or an extract of the body. The pipeline's own write comes back as a second event and is skipped, so it cannot loop.
2. Press **Preview**. One document becomes a web page, an email and a social post.
3. Type your name and press **Approve and publish**. Open **Delivery API**: only the published copy is there.
4. Pick **The Summit Jacket** (lifetime promise, "100% waterproof", "best in the world"), save, then publish. The gate blocks it and names each claim.
5. Pick **What the crew carried on the long loop** and save. No keyword matches, so the model is asked for one tag from the vocabulary. If it fails or answers off-list, the field stays empty. Either way publish is blocked until a person confirms the tags (type them in **Confirm tags**): a model tag is only checked against the vocabulary, not for being right.
6. Edit nothing and save **Meet the Ridgeline** again: the pipeline sees nothing missing and does nothing. Fields an editor wrote are never overwritten.
7. Press **Run eval** (per-class tagging, claim detector, summary grounding) and **Export the pattern** (schema, webhook subscription, rules and gates as JSON).

## Why it is built this way

- The content model is data (`schema.py`), so the same definition validates drafts, drives the pipeline and exports as a reusable pattern.
- Code decides, the model narrates. Tags must be in the vocabulary, and a model-suggested tag needs an editor's confirmation before publish. A model summary may only use numbers found in the article. Anything else is thrown away and the extractive fallback is used, with the reason shown.
- Every enriched field carries its source and, for model output, the tier that answered (the shared gateway may answer with a small CPU model or an offline template; the page says which).
- Publishing is a gate, not a button: schema valid, required fields present, no unprovable claims, a named approver.
- The page, the tests and the eval run with no model at all.

## Run it

```bash
cd projects/content-enrichment-pipeline
pip install -e ".[dev]"
uvicorn contentops.api:app --port 8050      # open http://127.0.0.1:8050
pytest -q
python -m contentops.evaluate               # exit 1 if a gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Each browser session gets its own in-memory lake (40 kept); a restart clears them. Container: non-root, `$PORT`, `GET /health`, 192 MB.
- `lake.py`: drafts and a published copy per document, a revision counter and an event per mutation (`create`, `update`, with `source` of `editor` or `pipeline`). Patches are schema-validated before they are applied.
- `enrich.py`: the webhook subscriber (`SUBSCRIPTION` documents the filter). Per field: tags from whole-word keyword scores (top 3), else one model word checked against the vocabulary; summary from the model at `temperature 0`, 60 tokens, checked by `llm.grounded` (digits subset, at most 240 characters), else the first sentence of the body; SEO title cut at a word boundary at 60 characters.
- `publish.py`: channel projections and the gate. The claim list is a handful of regexes, so it is a guard rail, not a legal review.
- Eval: 18 tagging cases (two are deliberately hard and missed by the rules, recall 0.875 against a 0.85 gate), 10 claim cases, 6 grounding cases. The sets are hand-written by the author and small; treat the numbers as a regression gate, not as accuracy.
- The webhook is called in-process. A real deployment would put a queue and retries between the CMS and the subscriber and make enrichment idempotent on `(id, rev)`; the `source` check shown here is the loop guard that deployment would also need.
- Backend is Python rather than TypeScript so it shares the portfolio's CI and container path; the content model and subscriber are plain data and small functions that port directly.
