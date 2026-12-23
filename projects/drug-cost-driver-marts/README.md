# drug-cost-driver-marts

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drug-cost-driver-marts-demo.tanglement.dev

![vendor file checks and the drivers of the change in drug spend](docs/screenshot.png)

A pharmacy benefits team is asked why drug spend went up and where it could come down. The answer depends on a drug price file from another company, and that file arrives with mistakes. This demo checks and cleans the file, will not publish while a price looks wrong, splits the change into price, volume and mix, lists lower-cost switches, and hides patient columns by role. All drugs, plans, people and claims are invented.

## Try it

1. Press **Reset sample data**, then **Run pipeline**. The file as received fails all three checks. Cleaning fixes the drug codes and repeated rows, but one Dostrel price is 31 times the last one, so publishing is blocked.
2. Type a reason in the **Reason** box and press **Keep previous price and publish**. Plan paid is up $154,957: price $55,669, volume $79,817, mix $19,471.
3. Read **Cost-saving opportunities**. Moving Arvelix pen to its biosimilar is worth $274,658 a quarter.
4. Press **Arvelimab-adbx pen** in the drivers table, then set **Signed in as** to *ML engineer*. Names, member numbers, birth dates, ZIP and fill dates read **masked**, and the access log records the read.
5. Press **Show client extract**. Groups under 11 members read **withheld**.

## Why it is built this way

- Each claim takes the price in effect on its fill date, so a later price file cannot rewrite last quarter.
- Price, volume and mix are measured per day of therapy, because a pen and a tablet cannot be added as units. A dbt test fails if the three parts do not add up to the change.
- Cleaning fixes only what has one right answer. A price that jumps more than 5 times waits for a person, who gives a reason.
- The patient-data tag sits on each column in the dbt schema file. Masking reads it, and a test fails if a column has no description or tag.

## Technical details

- dbt models in `dbt/models` hold the cleaning, the as-of-date join and the marts. The live page runs those same SQL files on DuckDB inside a FastAPI app; they use no Jinja beyond `ref` and `source`.
- `jobs/spark_clean.py` is the PySpark form of the cleaning and the price join, for full claim volumes. `dags/drug_cost_dag.py` is the nightly Airflow run.
- Tests in CI: `dbt build` with its tests gives the same drivers as the page; the PySpark job gives the same priced claims; Airflow loads the DAG in the right order and its price check stops the run; the API, masking and suppression.
- Not included: a cloud warehouse (nothing here has been run on Snowflake), sign-in (the role selector stands in for it), and a running Airflow or Spark cluster behind the live page. Data resets on restart, and visitors share it.

```sh
docker build -t drug-cost-driver-marts . && docker run -p 8080:8080 drug-cost-driver-marts
```
