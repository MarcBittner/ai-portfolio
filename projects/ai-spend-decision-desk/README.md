# ai-spend-decision-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-spend-decision-desk-demo.tanglement.dev

![decision desk screen](docs/screenshot.png)

A leadership team has more AI and data ideas than money, and one of them has already been announced. This desk says which to fund, which to pause until the data is safe to use, and which to stop. It then checks whether work already funded is being used and is paying back. The insurer and every figure are invented.

## Try it

1. Read the table under **Decisions**. **Member chat assistant** has been announced and is marked **Pause**, although its three year value is positive.
2. Press **Member chat assistant**. Under **For the finance conversation** see cost and benefit by year. Under **For the platform team conversation** see the controls below the bar and what each fix costs.
3. Set **First year budget** to 3000 and **Benefit confidence** to 55, then press **Run the numbers**. The assistant moves to **Stop**, and the data platform stays funded for the work it unlocks.
4. Press **Delivery check**. The self-service analytics platform is marked **Stop and redesign** because few people use it.
5. Press **Steering memo** to read the recommendation for the current inputs, then **Copy memo**.

## Why it is built this way

- A positive business case does not override a gate. Lineage, privacy, model risk and a named business owner must each meet the bar.
- The scoring rules are dbt models, so a data team can read, test and change them. The screen only shows their results.
- A shared data platform is judged with the ready work that depends on it, because on its own it rarely pays back.
- Money is handed out in a fixed order, foundations first and then return per dollar, until it runs out. The rule is simple enough to defend in a meeting.

## Technical details

- Python 3.11 or newer, FastAPI (`/docs`), dbt models on DuckDB, one HTML page with plain JavaScript.
- `dbt build` runs when the image is built. A request sets budget, confidence and bar inside a transaction, reads the views and rolls back, so visitors do not change each other's numbers.
- Present value uses a 10% discount rate over three years, with half the benefit counted in year one. The roadmap runs two delivery teams at once.
- Tests: pytest over a freshly built warehouse, plus dbt tests on keys and allowed values. Both run in CI.
- Not included: sign-in, saving scenarios, loading your own data, a Snowflake connection, a language model. The memo is filled from the figures by code.

```sh
docker build -t ai-spend-decision-desk . && docker run -p 8080:8080 ai-spend-decision-desk
```
