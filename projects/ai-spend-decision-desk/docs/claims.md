# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "A leadership team has more AI and data ideas than money, and two of them have already been announced." | dbt/seeds/initiatives.csv:2 | Read lines 2 and 9: Member chat assistant and Marketing copy generator are the two of eight rows with announced set to 1. The memo at 3000/55/2 withdraws both
- "Four controls can pause work that pays back. Lineage, privacy, model risk and a named owner each have to meet the readiness bar." | dbt/models/int_readiness.sql:4 | Scenario 20000/100/2: the assistant (value 1.75M) and the billing flags (1.24M) are paused
- "The limits: data quality and governance are scored too, but do not pause work. At bar 3, with the other inputs as they start, the data platform is funded with data quality below the bar." | dbt/models/int_readiness.sql:4 | Scenario 2400/70/3: platform Fund, data quality 2 against a bar of 3. Break attempt: at 900/70/3 it is Later and at 3000/55/3 it is Stop, so the sentence names the inputs
- "The bar is an input, and at 1 the member chat assistant is no longer paused." | dbt/models/mart_decisions.sql:43 | Scenario 2400/70/1: Later. Scenario 20000/70/1: Fund
- "The rules are dbt models. The decisions are SQL views that a data team can read and test. The page only shows them. The limit: the roadmap order and the memo text are written in Python." | dbt/models/mart_decisions.sql:40 | dbt build passed, and the page shows the view output. roadmap() and memo() are in src/desk/engine.py
- "Shared foundations are judged with the work that needs them. At 55 percent confidence the data platform loses money alone, and is still funded. The limit: that work counts even when the budget does not reach it. At a budget of 900 the platform is funded and the work that needs it is not." | dbt/models/mart_decisions.sql:1 | Scenario 3000/55/2: platform value -0.22M, Fund. Break attempt 900/55/2: platform Fund, triage and churn Later
- "Money is handed out in a fixed order. Foundations come first, then the highest return per dollar. The limit: once an initiative no longer fits, those after it wait too, even if a smaller one would fit." | dbt/models/mart_decisions.sql:24 | Scenario 2400/70/1: platform, fraud, churn and summaries are funded for 2100. Triage (650) does not fit, and documents (300), which would fit exactly, is Later too
- "One visitor's inputs do not reach another. Each request changes the scenario inside a transaction, reads the views and rolls back. The limit: requests take turns behind one lock." | src/desk/engine.py:60 | 12 requests on six threads with two scenarios: each result equal to the one run alone
- "The assistant moves to Stop." | tests/test_desk.py:34 | Browser: assistant Stop, platform "Funded for the work it unlocks"

## Not run

- The success message of Copy memo: the headless browser refused clipboard access, and the page showed its fallback text.
- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the old README.
