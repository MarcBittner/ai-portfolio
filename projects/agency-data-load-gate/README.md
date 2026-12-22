# agency-data-load-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agency-data-load-gate-demo.tanglement.dev

![A monthly delivery held because too many rows failed, with the reason for each row](docs/screenshot.png)

A public agency receives inspection results every month. If a bad file slips through, analysts and models work from wrong numbers. This demo loads each delivery, sets bad rows aside with the reason, holds the whole batch when too much is wrong, and publishes one clean row per facility. All the data is invented.

## Try it

1. Open the page. The **May delivery** has run and reads **Held**: 18 of 120 rows failed. **Quarantined rows** gives the reason for each one.
2. Type a name in **Your name** and a reason in **Reason for release**, then press **Release with sign-off**. It reads **Published**, and **Audit trail for this run** records who released it and why.
3. In **Delivery** choose **April delivery (vendor renamed two columns)** and press **Run load**. It is held at **enforce_schema**. Press **Apply approved mapping** to load it.
4. In **Published feature table**, press **Show source rows** on any facility to see the file lines behind its numbers.
5. Press **Download CSV** for the table. Under **Inspector notes, structured and redacted**, names, phone numbers and email addresses are masked.

## Why it is built this way

- A few bad rows go to quarantine, but more than 5% holds the batch. A file that broken usually means the sender changed something.
- A renamed column is never guessed silently. The mapping is shown and someone applies it.
- Releasing a held batch needs a name and a reason, so the audit trail can answer who accepted the data.
- Every feature row can be traced back to file lines, because a number nobody can trace cannot be defended.

## Technical details

- Python 3.11, Pandas and NumPy for the load, FastAPI for the page and the API (`/docs`), SQL against an in-memory SQLite facility registry.
- Four stages: `ingest_raw`, `enforce_schema`, `check_quality`, `publish_curated`. Each run logs its status, quarantined count and duration.
- `azure/adf-pipeline.json` describes the same four stages as an Azure Data Factory pipeline, and `azure/curated.sql` is the Azure SQL target table. Neither has been deployed: the demo runs without an Azure account.
- Tests (pytest) cover the hold and release rules, schema mapping, lineage totals, redaction, the download refusal and that the pipeline file matches the stages.
- Not included: Data Lake storage, a trained model, sign-in, and saved run history. Each run is computed afresh. Redaction uses simple patterns, not a full detector.

```sh
docker build -t agency-data-load-gate . && docker run -p 8080:8080 agency-data-load-gate
```
