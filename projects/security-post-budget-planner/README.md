# security-post-budget-planner

A security department is taking on a new building. This app says how many people the posts need once
leave, sick time and training are counted, what they cost a year against the approved budget, and what
hiring, overtime or a contract firm would cost for the missing hours. It writes the request for
leadership from the same figures. All data is made up.

**Live demo: [security-post-budget-planner.demo.tanglement.ai](https://security-post-budget-planner.demo.tanglement.ai)**

## Try it

1. Press **Start the guided tour**, or **Add the new building**.
2. Under **Closing the gap** compare hiring, overtime and contract.
3. Change a post, for instance who staffs the loading dock.
4. Copy the **Request for leadership**.

## How it works

- `core.py` holds the rules: worked hours per person are 2080 less leave, sick time and training.
- Overtime counts as workable up to 8 extra hours a week for each person on hand.
- The server stores nothing; each request carries the whole plan.
- Limits: one year, flat wage per role, no shift-by-shift roster, no hiring delay or turnover.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn postplan.api:app --app-dir src --port 8080
```
