# data-model-standards-desk-demo

[![demo-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/demo-ci.yml/badge.svg?branch=demo/data-model-standards-desk)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/demo-ci.yml)

A data engineering team keeps shipping models while its platform changes. This tool checks one warehouse
model against the team's standards for modeling, transformation, testing and documentation, runs its
tests in SQL on made-up rows, shows the query plan and the work it took, and shows which models a
proposed standard would send back.

Live: <https://model-standards-desk-demo.demo.tanglement.ai>. All data is made up.

## Try it

1. **Guided tour** walks through everything in six steps.
2. Pick `stg_survey_responses` and press **Run checks**: the unique test fails on repeated responses.
3. Press **Load the repair**: every standard passes.
4. Pick `fct_spend_daily`. Its answers are right; the plan shows a subquery that rereads the table. The
   repair uses a window function and returns the same rows for a fraction of the work.
5. **Roll out a standard**: tick a proposal and read who would have to change.

## Limits

The database is SQLite, so this shows the standards and the method, not a particular warehouse. A
visitor's SQL runs on a private in-memory copy: one read-only SELECT, with limits on work, memory and
rows (`tests/escape_check.py` tries the ways around them).

## Run it

```bash
pip install -e ".[dev]" && pytest -q && python tests/escape_check.py
uvicorn modeldesk.api:app --port 8080
```
