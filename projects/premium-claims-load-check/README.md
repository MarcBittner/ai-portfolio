# premium-claims-load-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://premium-claims-load-check-demo.tanglement.dev

![monthly load check screen](docs/screenshot.png)

A specialty insurer gets premium and claim files every month from the company that writes its policies. One wrong policy number or date can quietly change the loss ratio that underwriting reads. This loads the files, holds the wrong rows with a reason, shows that no money went missing and reports loss ratio by program. All data is invented.

## Try it

1. Press **Reset sample data**. September and October are loaded and one claim is held.
2. Press **Load November files**. The **Loss ratio** card changes and **Held rows** shows 5.
3. Under **Held rows**, find claim **CL-11-003**, "No accepted policy has this number". The **policy number** field already holds a likely match. Press **Correct and reload**. The row leaves the list and the loss ratio rises.
4. Under **Control totals**, read the **Difference** column: 0.00 for every file.
5. Under **Semantic model measures (DAX)**, open **SQL: star schema and earned premium** to see how the figures are built.

## Why it is built this way

- Wrong rows are held, not dropped or silently repaired. A report that hides them looks complete when it is not.
- Every load rebuilds the tables from the files and the saved corrections, so loading again cannot count anything twice and the files are never edited.
- Money is held in whole cents, so each control total ties exactly instead of within a rounding margin.
- A suggested fix is only filled into the field. A person decides whether it is right.

## Technical details

- Python 3.11, FastAPI and SQL on SQLite, in memory. One HTML page, no build step.
- Three layers: raw rows as text, then typed and checked rows plus held rows, then a star schema (`fact_premium`, `fact_earned`, `fact_claim`, `dim_program`, `dim_month`). The SQL is in `src/claimload/sql/`.
- `model/premium_claims.tmdl` is a short model definition in TMDL form with tables, relationships and DAX measures. The page reads the measures from it.
- Tests (pytest, run in CI) cover control totals, each planted fault, corrections, earned premium, and that every table and column the model names exists.
- Not included: Fabric, Data Factory or Power BI itself. The DAX is not executed; the SQL computes the figures. No sign-in; visitors share the data and a restart resets it.

```sh
docker build -t premium-claims-load-check . && docker run -p 8080:8080 premium-claims-load-check
```
