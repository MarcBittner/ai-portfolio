# Lakehouse access desk

Three checks for a Databricks data platform, on made-up data: Unity Catalog grants against a role model, an
AI-written SQL gate, and credential age, pipeline SLAs and idle cost. No Databricks, Azure or AI service is
connected. The grant rules are Python; the SQL runs on SQLite.

**Live demo: [lakehouse-access-desk.demo.tanglement.ai](https://lakehouse-access-desk.demo.tanglement.ai)**

## Try it

1. Press **Start the guided tour**, or work through the three cards.
2. **Review grants** finds 8 problems in the sample and gives the `REVOKE` / `GRANT` statements. Apply them: none left.
3. **Check the query**: the draft double counts revenue and is blocked; the repaired version passes.
4. Change the rotation period or the accepted idle share and recalculate.

## Limits

- The grant reader takes one `GRANT ... ON CATALOG|SCHEMA|TABLE ... TO` statement per line, six privileges, no inheritance below the catalog rules shown.
- The standard checks on SQL are text checks. The comparison with a known-good answer is what catches a wrong result, and it needs such an answer per task.

## Run

    pip install -e ".[dev]" && pytest -q
    PYTHONPATH=src python -m lakedesk.server   # http://localhost:8080

Python 3.11, standard library only.
