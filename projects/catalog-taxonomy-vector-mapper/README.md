# catalog-taxonomy-vector-mapper

A catalog team gets product data from many merchants, and every record has to land in one category taxonomy before it can be sold on a channel. This pipeline maps each product to its category by vector search, flags the records where the feed and the index disagree, then checks every product against each channel's schema, fixes what code can prove, asks a model to choose only among the retrieved candidates, and sends only the items that pass. Anything it cannot fix is held and says why.

**Live:** https://catalog-taxonomy-vector-mapper-demo.tanglement.ai (synthetic data from a made-up trail-gear shop; the model is the shared free gateway and the page says which tier answered).

## Try it in three minutes

1. In **Map a product to the taxonomy**, press **Find category** for "noise cancelling wireless earbuds". The five nearest of 27 categories come back with cosine scores. Try "carbon trekking poles", "espresso machine" or "3-seat couch": the taxonomy covers more than the sample shop.
2. Press **1. Run the pipeline (no AI)**. Seven steps run (raw feed, products, taxonomy index, mapped, validated, repaired, delivered) with row counts and timings. The Taxonomy column shows whether the vector index agrees with the feed's category.
3. Click **RGL-0016** (running shoes filed under hiking boots). The index confidently disagrees, so the item is flagged for review; nothing is changed automatically.
4. Click **RGL-0005** (a title stuffed with keywords). One item passes one channel and fails another: the title limit differs per channel.
5. Press **2. Run with AI repair**. Items that code cannot fix (a missing description, a missing category, a title still too long) get a model proposal. Open **RGL-0007**: the model may only choose a category from the retrieved candidates, and the gate shows whether it accepted.
6. Press **3. Run the eval**. It tries hostile or sloppy proposals (rewrite the price, invent a number, drop the brand, an off-taxonomy category, an injected instruction) and shows each is rejected, plus a labelled category set scored against the vector index.

## Why it is built this way

- Retrieval first, model second. The taxonomy is embedded into a vector table; the model sees only the top candidates and its pick must be one of them.
- Code decides, the model proposes. The model may touch three fields only (title, description, category). Anything else, such as a price, is rejected before it is looked at.
- Every proposal is validated against the same channel rules and against the item's own data: a title may only use words already in the original and must keep the brand; a description may not contain a number the item does not have.
- Held items are not sent. Fixes are listed per item with before and after values, so a person can audit them.
- The page, the tests and the eval all run with no model.

## Run it

```bash
cd projects/catalog-taxonomy-vector-mapper
pip install -e ".[dev]"
PYTHONPATH=src gunicorn catalogmap.site:application --bind 127.0.0.1:8080   # open http://127.0.0.1:8080
pytest -q
python -m catalogmap.evaluate        # exit 1 if a gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

- Python 3.11, Django 5 (settings configured in code, no database, no sessions), gunicorn, DuckDB, pydantic. One static page, no build step. Container: non-root, `$PORT`, `GET /health`, 320 MB.
- `pipeline.py`: seven assets in asset-graph order (raw, products, taxonomy_index, mapped, validated, repaired, delivered). Raw rows are loaded into DuckDB, normalised and de-duplicated in SQL (window function on id), rule violations and outcomes are stored as tables and the per-channel summary is a `GROUP BY`. Each asset reports rows in, rows out and milliseconds.
- `taxonomy.py`: the vector index. `embed()` is a deterministic hashed word and character-trigram vector (512 dimensions, no model download). Each category contributes several facet vectors (path, leaf name, each keyword) stored in a DuckDB in-memory table `taxonomy_vec (id, path, facet, vec FLOAT[512])`; `search()` is one SQL query using `list_cosine_similarity` with `max(...) GROUP BY id`. A hit is confident when the top score clears 0.30 and leads the runner-up by 0.08. In production the same shape would sit on a managed vector store and a learned embedding.\n- `channels.py`: three simplified rule sets (title length, promotional wording, description length, price format, availability enum, https image, GTIN check digit, category). They are modelled on the kind of limits channels publish, not copied from any live spec.
- `repair.py`: the category proposer is the vector top hit; the model prompt lists the five retrieved candidates and a model pick outside them is rejected. Deterministic fixes (price format, availability value, all-caps title, promo words), then proposals. `accept()` is the trust gate; the proposal shape is a pydantic model with a `Literal` field. This uses pydantic validation directly, not an agent framework.
- `llm.py`: gateway client, one retry on HTTP 429 honouring `Retry-After`. Up to 10 model jobs per run, 3 in parallel; description and category are item-level and are asked once, titles once per channel.
- `evaluate.py`: gate cases, a labelled category set for the rules proposer, and the whole pipeline offline. `python -m catalogmap.evaluate` is a regression gate.
- Limits: the free CPU model is small and slow on a cold request (tens of seconds); repeated identical requests come from the gateway cache. Feeds are capped at 40 rows.
