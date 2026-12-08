# product-feed-channel-pipeline

An online shop keeps its products in one messy spreadsheet. Shopping channels each want that data in their own shape, with their own limits, and they reject whatever does not fit. This pipeline takes the spreadsheet, checks every product against each channel's rules, fixes what code can prove, asks a model to propose the rest, and sends only the items that pass. Anything it cannot fix is held and says why.

**Live:** https://product-feed-channel-pipeline.demo.tanglement.ai (synthetic data from a made-up trail-gear shop; the model is the shared free gateway and the page says which tier answered).

## Try it in three minutes

1. Press **1. Run the pipeline (no AI)**. Five steps run (raw feed, products, validated, repaired, delivered) with row counts and timings. Each channel shows how many items were clean, fixed or held.
2. Click **RGL-0005** (a title stuffed with keywords). One item passes one channel and fails another: the title limit differs per channel.
3. Press **2. Run with AI repair**. Items that code cannot fix (a missing description, a missing category, a title still too long) get a model proposal. Open **RGL-0007**: the proposal, its source and whether the gate accepted it are listed. If the model is busy, the rules fallback answers and the page says so.
4. **RGL-0008** (bad barcode check digit) and **RGL-0009** (non-https image) stay held on every channel. No model can invent a barcode, so none is asked.
5. Press **3. Run the eval**. It tries thirteen hostile or sloppy proposals (rewrite the price, invent a number, drop the brand, an off-list category, an injected instruction) and shows that each is rejected, plus the good ones accepted.
6. Pick the clean feed and run it: nothing changes.

## Why it is built this way

- Code decides, the model proposes. The model may touch three fields only (title, description, category). Anything else, such as a price, is rejected before it is looked at.
- Every proposal is validated against the same channel rules and against the item's own data: a title may only use words already in the original and must keep the brand; a description may not contain a number the item does not have; a category must be in the taxonomy.
- Every failed model attempt is shown with its reason, then the rules fallback is tried and validated the same way.
- Held items are not sent. Fixes are listed per item with before and after values, so a person can audit them.
- The page, the tests and the eval all run with no model.

## Run it

```bash
cd projects/product-feed-channel-pipeline
pip install -e ".[dev]"
PYTHONPATH=src gunicorn feedpipe.site:application --bind 127.0.0.1:8080   # open http://127.0.0.1:8080
pytest -q
python -m feedpipe.evaluate        # exit 1 if a gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

- Python 3.11, Django 5 (settings configured in code, no database, no sessions), gunicorn, DuckDB, pydantic. One static page, no build step. Container: non-root, `$PORT`, `GET /health`, 320 MB.
- `pipeline.py`: five assets in asset-graph order. Raw rows are loaded into DuckDB, normalised and de-duplicated in SQL (window function on id), rule violations and outcomes are stored as tables and the per-channel summary is a `GROUP BY`. Each asset reports rows in, rows out and milliseconds.
- `channels.py`: three simplified rule sets (title length, promotional wording, description length, price format, availability enum, https image, GTIN check digit, category). They are modelled on the kind of limits channels publish, not copied from any live spec.
- `repair.py`: deterministic fixes (price format, availability value, all-caps title, promo words), then proposals. `accept()` is the trust gate; the proposal shape is a pydantic model with a `Literal` field. This uses pydantic validation directly, not an agent framework.
- `llm.py`: gateway client, one retry on HTTP 429 honouring `Retry-After`. Up to 10 model jobs per run, 3 in parallel; description and category are item-level and are asked once, titles once per channel.
- `evaluate.py`: gate cases, a labelled category set for the rules proposer, and the whole pipeline offline. `python -m feedpipe.evaluate` is a regression gate.
- Limits: the free CPU model is small and slow on a cold request (tens of seconds); repeated identical requests come from the gateway cache. Feeds are capped at 40 rows.
