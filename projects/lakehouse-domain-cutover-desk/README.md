# lakehouse-domain-cutover-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lakehouse-domain-cutover-desk.demo.tanglement.ai

![promotion gate, medallion run and reconciliation screen](docs/screenshot.png)

A company is moving its daily revenue report from an old nightly SQL job to a data lakehouse. The new numbers do not match the old ones, and nobody can switch over until someone can say why. This desk runs the new pipeline, explains each gap, hides personal data from people who should not see it, and blocks production until both are done. All data is invented.

## Try it

1. Press **Run pipeline**. Fourteen raw order rows become ten clean ones, two bad orders are listed with the rule they failed, and six revenue figures differ from the old report, each with its reason.
2. Press **Sign off** on each of the six rows marked *needs sign-off*.
3. Under **Classification of tax_id** choose *personal*. The gate at the top changes to **Ready for approval**.
4. Set **Read as** to *Sales analyst, west*. Only the west customer is left, with name and tax id hidden and the email cut to its domain.
5. Press **Approve promotion**, then pick *governance.sql* under **File** to read the masks and grants that would ship. **Reset sample data** starts over.

## Why it is built this way

- A gap counts as explained only when its named causes add up to the exact amount. A changed figure in the old report shows as *unexplained* and cannot be signed off.
- Gold joins each order to the region the customer had on the order date, so a customer who moves does not rewrite past revenue.
- A column with no classification is hidden from everyone and blocks production. Forgetting to decide is never the same as public.
- The desk and the Databricks bundle are written from the same SQL and rules, so the reviewed logic is the shipped logic.

## Technical details

- Python 3.11, FastAPI, DuckDB for the bronze, silver and gold SQL. Plain HTML and JavaScript.
- The bundle has `databricks.yml`, a PySpark Lakeflow Declarative Pipeline with Auto Loader and expectations, Unity Catalog row filter, column mask and grant SQL, and a GitHub Actions deploy with OIDC and an approval gate.
- Tests cover the row counts, the dropped rows, the reconciliation including an unexplained figure, the gate, the masks, and that the generated YAML and Python parse.
- Not included: the bundle has not been run against a Databricks workspace, and there is no Terraform, sign-in or stored state. Visitors share one session.

```sh
pip install . && uvicorn cutdesk.app:app --port 8080
```
