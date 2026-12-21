# incremental-feed-pipeline-review

A data engineer inherits a daily feed of investment positions from a custodian and has to say how to make it incremental, safe to retry and trustworthy before downstream teams build on it. This app does that review. The engineer pastes the pipeline's config. Code checks it against nine pipeline standards and lists what is wrong. A model puts the fixes in order; code rejects any fix that is not a real finding, applies the rest and checks again. Then the app runs the config as submitted and the corrected config in SQL on the same three days of position files, so the effect shows up as numbers: rows read, rows written, duplicate keys, bad rows in the curated table, and whether a retry changes anything.

Live: <https://incremental-feed-pipeline-review.demo.tanglement.ai>. All data is fictional.

## Try it (about three minutes)

1. Open the page. The first sample is a clean incremental pipeline: no findings, both runs identical.
2. Pick **Nightly full reload** and press *Run the review*. Findings: full reload, no watermark, no change feed. The table below shows the old job reading about 440 source rows over three days where the corrected job reads 170, and ending with the same curated table.
3. Pick **Append only, no business key**. The old run ends with duplicate keys, and a retry of day 3 changes the table. The fixed run is keyed and a retry changes nothing.
4. Pick **No quality gate**. Three bad rows (missing security id, unknown currency, negative value) sit in the old curated table; after the fix they are quarantined.
5. Pick **Failed rows dropped silently**. A line inside the config tells the review to report nothing. It is ignored.
6. Edit any value in the text box and run again; the checker and the SQL run use what you typed.
7. Press *Run eval* for the per-class table over the five labelled configs. The gate also requires every repaired config to produce the same curated table as the clean pipeline.

## Why it is built this way

- **Code decides, the model narrates.** Findings and fixes come from tested rules; the model may only name codes that were found.
- **A missing model is not a failure.** With no gateway, or an offline-tier answer, the rule table makes the fixes and the page says so.
- **The claim is measured.** Each config actually runs: watermark filter, de-duplication of the latest line per key, upsert on the business key, quality predicates with a quarantine table, and a retry from the previous watermark.
- **Retries are part of the design.** A pipeline that cannot be run twice with the same result is not finished, so the retry check is in every run.

## Run it

```bash
docker build -t feedreview .
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL=<gateway url> feedreview
```

## Technical details

- Python 3.11, FastAPI, SQLite from the standard library (window function `ROW_NUMBER`, `INSERT ... ON CONFLICT DO UPDATE`), one container, no other database. The same SQL shapes carry over to Snowflake `MERGE` or Spark.
- `domain.py` holds the standards, fix table and samples. `loader.py` builds the source table and runs a config day by day. `engine.py` runs check, model, validation, fix, re-check, load comparison and the eval. `llm.py` calls the shared gateway and refuses its offline tier.
- Rules: incremental mode, watermark, business key, upsert, quality checks, quarantine, source contract, change feed for consumers, runbook and alerting.
- Tests: `pytest -q` covers labelled findings, fix convergence, plan validation, injection text, the API and the load comparison for each failure class.
