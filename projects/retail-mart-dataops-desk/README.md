# Retail shelf-analytics mart desk

A retail shelf-intelligence platform runs autonomous robots that scan store shelves and turns what they see into compliance and availability insights for retail clients. The data engineering foundation behind that looks like this: ingest the application Postgres database, product catalogs from Google Cloud Storage, inbound client planograms, Jira issues and web analytics into a warehouse; build dbt-style staging, dimension and mart models for AI and BI tools; run traceable inbound feeds and outbound client extracts; hold data quality, role-based access with PII masking, and query cost under control; and publish governed metric definitions anyone can query. This page runs that whole cycle on synthetic data: pick a sample, press **Run the guided pipeline**, and read each stage. Every company, store, product and event is invented.

**Live:** https://retail-mart-dataops-desk-demo.tanglement.dev · all data is synthetic.

## Try it (about three minutes)

1. Open the page. **Clean daily run** is selected. Press **Run the guided pipeline**. Walk the sections: A ingest and feed checksums, B dbt-style models and lineage, C data-quality tests, D inbound batches and the two client extracts with row trace, E access and PII checks, F cost guard, G governed metrics and the AI/BI answer.
2. Pick **Planogram feed drift** and Run. Three tests fail on the latest inbound batch (unknown product, duplicate store slot, negative facing count). The bad rows are held in quarantine, the models rebuild, and the rerun is clean. The client extract cites the new batch id and checksum.
3. Pick **Access policy regression** and Run. Three governance findings appear (unmasked PII for analysts, a raw table opened to client readers, no row filter). The applied policy fix restores least privilege; the access table shows a masked manager email, a `client_id = 'client-a'` row filter, and a denied raw-table read.
4. Pick **Runaway dashboard query** and Run. The unfiltered export scans 900 MB and is blocked by the per-query cap; the suggested partition filter scans 210 MB, and the monthly projection drops back under the $25 budget.
5. In **Ask a governed metric question**, ask "What is our planogram compliance rate?" or "How many ops issues are still open?". The model may only choose a metric id from the governed catalog; code runs the catalog SQL. An unknown metric id is rejected and the rule matcher answers.
6. Press **Run eval** for the labelled checks over all four runs, metric values, policy controls and question routing.

## Why it is built this way

- **Code decides, the model only picks from a governed catalog.** Data-quality tests, quarantine rules, access policy, cost caps and metric SQL are plain code. For an AI/BI question the model may name one metric id; code rejects anything outside the catalog and executes only the stored metric SQL, so a question cannot inject SQL.
- **Every batch and every extract is traceable.** Inbound feeds carry a batch id, row count, source URI and content checksum; models and extract manifests carry model versions; each extract row lists the scan ids and source batches behind it.
- **Quarantine instead of silent drops.** Bad inbound rows are moved to a quarantine table with a reason, the models rebuild, and tests must pass before the pipeline gate opens.
- **Least privilege with PII tags.** PII columns are tagged in the schema metadata, masked for roles without clearance, and client readers are restricted to one mart with a client row filter; raw and staging tables are denied to them.
- **Cost is estimated before a query runs.** Table partition metadata drives scan estimates against a per-query cap and monthly budget; blocked queries come with a partition-filter rewrite and its projected savings.
- **Measured, not claimed.** The eval checks the four labelled runs, metric values against the synthetic data, metric definition validity, masking and row-filter behaviour, and question routing.

## Run it

```bash
docker build -t martdesk .
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL=<gateway url> martdesk
```

Or locally:

```bash
pip install -e ".[dev]"
uvicorn martdesk.api:app --app-dir src --port 8080
pytest -q
```

With no gateway set, the AI/BI question step uses the rule matcher and the page labels it.

## Technical details

- Python 3.11, FastAPI, one static page, one container, no external database. The warehouse is an embedded SQLite database built fresh for each run, so the model and test SQL executes for real.
- **Sources** (`domain.py`): deterministic synthetic batches for Postgres (`stores`, `shelf_scans`), Google Cloud Storage (`raw_gcs_products`), an inbound planogram feed, Jira (`raw_jira_issues`) and web analytics (`raw_web_events`), plus a `feed_registry` with SHA-256 batch checksums.
- **Models**: 11 dbt-style models in staging, intermediate and mart layers (`stg_*`, `dim_product`, `fct_shelf_scans`, `mart_planogram_compliance`, `mart_client_reporting`, `mart_ops_directory`), each with `depends_on`, version, layer and SQL. `warehouse.py` builds them in order and records lineage.
- **Tests**: 13 schema-style tests (`not_null`, `unique`, `accepted_values`, `relationships`, `unique_combination`, `accepted_range`, `source_freshness`, `feed_integrity`) expressed as SQL that counts failing rows.
- **Quarantine**: planogram rows violating the inbound rules (unknown product, duplicate store/slot in the latest batch, `expected_facings < 1`) move to `quarantine_inbound_feed` with a reason; the batch is marked `quarantined_rows_held`.
- **Feeds and extracts**: inbound batches come from `feed_registry`. Outbound `mart_client_reporting` extracts are built per client with delivered columns, SHA-256, model versions, source batches, and per-row scan ids.
- **Access** (`domain.py` + `warehouse.py`): roles (`data_engineer`, `analytics_engineer`, `bi_analyst`, `client_reader`) with granted table sets, `mask_pii` and `client_scope`. Policy checks look for unmasked PII, a missing client row filter and raw/staging access for analyst or client roles.
- **Cost**: simulated storage bytes and partition counts per table; scan estimate = table bytes × partition fraction; $6.25 per TiB; 250 MB per-query cap; $25/month budget with 4 model builds a day. Model build cost sums the storage bytes of each model's inputs.
- **Metrics and AI/BI**: five governed metrics with definition, owner, version, source and read-only SQL. `llm.py` calls the shared gateway and refuses its offline tier; `engine.ask` validates the metric id, uses the rule matcher when no model answers or the id is invalid, and returns the definition, value, SQL and lineage. The sample fixtures, storage stats and cloud sources are synthetic stand-ins; the same model, test and metric definitions map onto dbt on BigQuery, and no cloud account is used.
- **Tests**: `pytest -q` covers scenario expectations, quarantine, policy remediation, cost guard, extract traceability, metric values and definitions, question routing, rejected model metrics, SQL-injection safety and the API.
