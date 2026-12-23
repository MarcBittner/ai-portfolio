# eudr-farm-list-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://eudr-farm-list-check-demo.tanglement.dev

![farm list check screen](docs/screenshot.png)

Coffee sold into the EU has to be traced to farm plots with no forest loss after 31 December 2020. The farm lists that buyers send are messy: swapped coordinates, points where a polygon is needed, plots that overlap. This demo checks a list, says which farms are ready, which rows need fixing and which touch forest loss, and shows why for any one farm. All farms and forest loss data are invented.

## Try it

1. Press **Load sample list**. You see 9 **Ready**, 7 **Needs fixing** and 2 **Forest loss flag**, and farm F-003 opens under **Trace F-003** with a drawing of the plot, each check and the row as it arrived.
2. Press **Trace** on F-007. The row was sent with latitude and longitude swapped; it was put back and the change is noted.
3. Press **Trace** on F-016, then set **Rules** to **Draft update (invented, stricter)**. F-016 moves from **Ready** to **Forest loss flag**, and the counts become 8, 7 and 3.
4. Press **Download results CSV** for a list of what to fix, row by row.
5. Press **Compare query plans** to see the deforestation query with and without its spatial index.

## Why it is built this way

- The checks run inside PostgreSQL, in one PL/pgSQL function over the whole list. The geometry stays next to its index, and the same answer comes out for the app, the export and a support question.
- Rule numbers (decimal places, polygon size limit, overlap allowed) are rows in a table. When guidance changes, both versions run side by side and you see which farms change before switching.
- Intake repairs are recorded on the row. A silent fix would make a later "why was this rejected?" impossible to answer.
- A point with a declared area is checked as a circle of that area, because forest loss next to the point is still on the farm.

## Technical details

- Python 3.11, Flask, gunicorn, PostgreSQL 15 with PostGIS through psycopg with parameterised SQL. Plain HTML and JavaScript.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data is rebuilt on restart, and visitors share it.
- A GiST index on 30,000 invented detections; the query plan button runs `EXPLAIN ANALYZE` live.
- Tests: pytest against a real PostGIS, run in CI. They cover the intake repairs, every sample verdict, the rule change, the export and the query plan.
- Not included: real satellite data, a deforestation model, country borders (countries are bounding boxes), sign-in. The rules are a small subset of the regulation, and the draft rule set is made up.

```sh
docker build -t eudr-farm-list-check . && docker run -p 8080:8080 eudr-farm-list-check
```
