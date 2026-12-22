# project-margin-reconciliation

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://project-margin-reconciliation-demo.tanglement.dev

![month close screen with three open exceptions](docs/screenshot.png)

An engineering and design firm reports margin by project every month, and nobody trusts the report until it matches the general ledger. Here it does not match. The screen names the three source rows that cause the gap, lets you correct each one, and shows each practice lead only their own projects. The firm, projects, people and figures are invented.

## Try it

1. Press **Reset data**. A red line says three month and account lines differ from the ledger, $73,000 in total. *Bridge condition inspections* shows a margin of -$86,500.
2. Press **Exclude batch**, then **Load accrual**, then **Map to WP-2104**. The report figures do not move yet.
3. Press **Refresh model**. The line turns green: **Ties to the ledger**. The bridge margin is now -$39,000, still a loss, and its forecast margin is -$82,000.
4. Click **Bridge condition inspections** to see its cost, revenue and hours by month.
5. Set **View as** to **Geospatial lead**. Two projects remain and the ledger check is hidden.

## Why it is built this way

- Source rows are never edited. A correction is its own row (an excluded batch, a code mapping, an included accrual), so it can be reviewed and undone.
- A stored procedure builds a star schema from the sources. It drops lines with an unknown project code and logs how many, so a silent loss shows on screen.
- Practice access is PostgreSQL row-level security, not a filter in the page. The report queries run as a role that cannot see other practices.
- The Power BI model is in the repo as text (TMDL), so a change to a DAX measure can be reviewed like any other code.

## Technical details

- PostgreSQL 15: staging schema, `model.refresh_model()` (PL/pgSQL), `dim_project`, `dim_date`, `fact_project_finance`, reconciliation and exception views.
- `model/`: TMDL tables with DAX measures and Power Query (M) sources, relationships, and one security role per practice. These files have not been opened in Power BI, and the figures on screen come from the SQL view, not from DAX.
- Python 3.11 with FastAPI (`/docs`) and a plain HTML and JavaScript page. One Docker image with its own PostgreSQL, or set `DATABASE_URL`. Data is shared by visitors.
- Tests run against a real PostgreSQL: the three gaps, the fixes, the measures, row-level security, and that the model files name only columns that exist.
- Not included: sign-in (the **View as** menu stands in for it), scheduled refresh, deployment pipelines.

```sh
docker build -t project-margin . && docker run -p 8080:8080 project-margin
```
