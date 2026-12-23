# one-revenue-model

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://one-revenue-model-demo.tanglement.dev

![three reports showing different revenue next to the shared model](docs/screenshot.png)

A consumer brand sells online, through a marketplace and in retail stores. Its board deck, retail report and marketing dashboard each work out revenue their own way, so nobody trusts the numbers. This demo replaces the three old jobs with one tested model, explains every dollar of difference, and holds back bad data. All data is invented.

## Try it

1. Press **Reset data**. The **Board, retail, marketing** tab shows each report's number today, the shared model's number, and a table of why they differ. **Unexplained** is $0.00.
2. Open **Old job SQL** under **Board deck**, then press **Move report to shared model**. The card now shows the shared number as what the report shows.
3. Open **Pipeline incidents** and press **ERP sends last week's invoices twice**. The banner reads **Publish blocked** and the last good number stays published.
4. Press **Investigate**. You see the cause, what the month would have been off by, and the fix. Press **Apply fix and rebuild** and version 2 is published.
5. Open **Warehouse cost** and press **Estimate cost**. It compares rebuilding each table in full with re-reading only the newest days.

## Why it is built this way

- Net revenue is defined once, in one dbt model. Retail counts what retailers are invoiced less their deductions, not the shelf price shoppers paid.
- A report moves off its old job only when the whole difference is explained and every test passes, so its owner is not surprised by a new number.
- Tests run before publishing. A failed build leaves the last good tables in place.
- The investigation is a fixed set of queries, not a language model, so the same fault always gives the same answer.

## Technical details

- Python 3.11, FastAPI (`/docs`), a dbt project (staging and mart models, column tests, two custom SQL tests), DuckDB in memory as a stand-in for a cloud warehouse, one static page.
- The app runs the dbt model and test files with a small runner of its own, to stay light. A test runs real dbt on the same data and checks that both agree.
- Tests (pytest) cover all six months reconciling to the cent, the three feed faults, the publish gate, the cost estimate and the dbt agreement.
- Not included: real connectors, scheduling, sign-in. Data is in memory, shared by visitors and reset on restart. Cost figures are estimates from the inputs on screen.

```sh
docker build -t one-revenue-model . && docker run -p 8080:8080 one-revenue-model
```
