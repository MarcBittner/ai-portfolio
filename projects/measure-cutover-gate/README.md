# measure-cutover-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://measure-cutover-gate-demo.tanglement.dev

![release gate screen](docs/screenshot.png)

A healthcare data team is rebuilding an old job that reports quality measures, such as how many diabetes patients had a blood sugar test. If the new version quietly gives different numbers, health plans and doctors act on wrong ones. This demo compares old and new patient by patient, says why they differ and who owns each fix, and refuses the release until every difference is fixed or signed off. All patients, claims and records are invented.

## Try it

1. Open the page. It says **Blocked: the legacy job stays on** and lists three causes. Press **Promote to production**: it is refused.
2. Press **Apply person matching fix**. The data tests all pass, yet the diabetes numbers still differ.
3. Press **Apply diabetes code fix**. Diabetes and blood pressure now match. Only breast cancer screening differs, because the old job counted reversed claims.
4. Type a reason of at least 15 characters in **Why the reversed claims difference is correct** and press **Sign off difference**. It says **Ready to promote**.
5. Press **Promote to production** and read **Update for leadership**.

## Why it is built this way

- Old and new are compared per patient and measure, not by total rate. Two errors can cancel out in a total.
- Passing data tests is not enough to release. The missing diabetes codes pass every test and only the comparison finds them.
- A real difference can be accepted, but only with a written reason, and the sign-off covers that cause alone. The old job is sometimes the wrong one.
- Each cause names an owning squad and a next step, so the report to leadership is a list of actions.

## Technical details

- dbt models and tests on DuckDB, Python 3.11, FastAPI (`/docs`), one static page.
- The image build runs `dbt run` and `dbt test` for each of the four fix combinations. The page reads those results, and the buttons choose between them.
- The old job is one SQL script, `src/cutovergate/legacy.sql`. Models are in `dbt/`.
- Tests run the same dbt builds and cover the causes, the sign-off rule and the refused promotion.
- Not included: Spark or a warehouse, orchestration, sign-in, saved sign-offs (they last for the page visit). The measures are simplified and are not certified quality measures.

```sh
docker build -t measure-cutover-gate . && docker run -p 8080:8080 measure-cutover-gate
```
