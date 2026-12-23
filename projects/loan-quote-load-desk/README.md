# loan-quote-load-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://loan-quote-load-desk-demo.tanglement.dev

![load desk screen](docs/screenshot.png)

A data team at a lending and insurance marketplace must know each morning whether the report can be sent. Overnight files arrive with a renamed column, repeated records and impossible values, and a worker can die half way. This demo loads those files, stops or sets aside what is wrong, and says whether the numbers can be trusted. All data is invented.

## Try it

1. Open the page. The red banner says **Do not send the report** because every source is more than 24 hours old.
2. Press **Load 2 March files**. Run 2 shows **stopped**: the lender offer file renamed `apr` to `apr_pct`, so nothing was loaded.
3. Press **Map apr_pct to apr**, tick **Kill the worker mid-load** and press **Load 2 March files**. Run 3 shows **failed** and every table is as it was before.
4. Untick **Kill the worker mid-load** and press **Load 2 March files**. The banner turns green, 27 applications are added, 4 replayed records are skipped and 2 bad rows appear under **Rows set aside**. Press it once more: 0 applications are added.
5. In **Borrower credit band**, choose **as it is now**. Three borrowers moved up a band, so their earlier loans move with them. **as it was when they applied** keeps the report as it was decided.

The free server sleeps when idle, so the first visit can take a minute.

## Why it is built this way

- A changed file shape stops the whole load. Guessing which column means what would put wrong rates into a report without anyone noticing.
- A bad row is set aside with the rule it broke, and the rest of the batch loads. One wrong record should not delay the whole report.
- The load is one transaction and records are matched by id, so the answer to a failure is simply to run it again.
- Borrower attributes are kept as history (type 2), and each application points at the version that was true that day.

## Technical details

- Python 3.11, FastAPI, DuckDB in memory. The modelling is plain SQL in `src/loadq/sql/`, shown on the page as it runs.
- Model: `fact_application` (one row per application), `fact_quote` (one row per insurance quote), `dim_borrower` (one row per borrower per version).
- One micro-batch stands in for the event stream. There is no message broker or scheduler.
- Each visitor gets a private copy of the warehouse. The last 6 are kept, and a restart clears them.
- Tests (pytest, run in CI): schema change, rollback and retry, running a batch twice, bad rows, borrower history, visitor isolation.
- Not included: sign-in, alert delivery, compute cost tuning, a real warehouse such as Snowflake or SQL Server.

```sh
docker build -t loan-quote-load-desk . && docker run -p 8080:8080 loan-quote-load-desk
```
