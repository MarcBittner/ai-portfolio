# cat-exposure-warehouse

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cat-exposure-warehouse-demo.tanglement.dev

![warehouse screen after the June delivery, with five rows held](docs/screenshot.png)

A specialty property insurer has to know how much it has insured in each earthquake, hurricane and flood zone, and how much of one event it would pay itself. That answer is built from files sent by different systems and partners, and one bad file can quietly change it. This demo loads those files, checks them, and changes the published numbers only when every check passes. The data is invented.

## Try it

1. Open the page. It reads **Published numbers: May month end**, with **Zones above treaty limit** under it.
2. Press **Load June delivery** and wait about 15 seconds. The run reads **Blocked: published numbers unchanged**, lists each failed check with the failing rows, and shows **Rows that break a rule (5)**.
3. Press **Hold bad rows and re-run**. The run reads **Published**, the five rows are listed with a reason, and **Insured value in force** moves to the June figure.
4. Press **Load June resend (partner file cut off)**. It is blocked by **Premium ties to each sender's control total**, which shows the declared and received premium.
5. Open **Data model and lineage** to see each model, what it reads and its SQL. **Reset to May** starts over.

## Why it is built this way

- The checks are dbt tests inside `dbt build`, so a failed check skips every model that depends on it. Publishing is a file swap that happens only after a fully green run.
- Bad rows are held and listed, never dropped silently. Each has a reason someone can send back to the sender.
- Premium is compared with the total each sender declares. A short file has no bad rows in it, so row checks alone would pass it.
- Each sender has its own staging model. A new partner is a new model, and the reporting tables do not change.

## Technical details

- SQL and Python 3.12. dbt Core with the DuckDB adapter: 10 models, 1 seed, 10 tests.
- Three staging models (a CSV policy export, a CSV partner bordereau in cents and its own codes, JSON Lines claims), a rejected rows model, a policy dimension, a claim fact and two reports.
- FastAPI serves the page and the REST API (`/docs`). One Docker image that runs in 256 MB.
- The event scenario is deliberately simple: a flat damage ratio per peril applied to the insured value in a zone, then one excess of loss treaty. It is not a catastrophe model.
- Tests: pytest loads all three deliveries through dbt and checks the blocking, the holding, the control totals and the reinsurance split.
- Not included: a cloud warehouse (DuckDB stands in), a scheduler, sign-in. Visitors share one copy of the data.

```sh
docker build -t cat-exposure-warehouse . && docker run -p 8080:8080 cat-exposure-warehouse
```
