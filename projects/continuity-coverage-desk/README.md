# Continuity and coverage desk

An IT team of four runs eight critical systems. This app shows which of them hang on one person, what
stops when that person is out, and what is overdue: recovery tests, access reviews, business associate
agreements, contract renewals and penetration test fixes. Each gap can be given an owner and a date,
and one press writes the summary for leadership.

The people, vendors, findings and dates are invented. Nothing is connected to a real system.

**Live demo: [continuity-coverage-desk.demo.tanglement.ai](https://continuity-coverage-desk.demo.tanglement.ai)**

## Try it

1. Read the count of urgent gaps with no plan.
2. Under **Who is out?** press a name and see which systems nobody left can run.
3. Press **Plan all urgent gaps**, or the button on one card. The gap stays listed as planned.
4. Press **Write the report** and download it.

## How it works

- `records.py` holds the made-up team, systems, vendors, findings and reviews.
- `core.py` holds the rules. A backup who has not been trained does not count as cover.
- Each request starts from the same records, so nothing is stored.
- Limits: the date is fixed, there is no connector to an identity provider or ticket system, and the
  test schedules are examples.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn contdesk.api:app --app-dir src --port 8080
```
