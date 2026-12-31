# Payment change gate

A small release check for changes to payment integrations inside accounting and ERP software. It answers three
questions for one change: may it go to QA, what has to be fixed, and who may decide an exception.

A demonstration with made-up data.

- Code checks (C# and Python): card data on the server, hard-coded credentials, missing sign-in, ownership and
  rate-limit checks, money calls without an idempotency key, timeouts treated as declines, gateway calls inside a
  save, whole requests in logs.
- Process checks: design note, checklist and scan, second reviewer, failure-path tests, training, platform version
  matrix, open critical or high findings.
- Security rules cannot be waived. The others can, by a tech lead with a written reason, and the reason goes into the
  decision record.

The checks are line patterns, not a code analyser: they can miss a fault and can flag correct code.

## Run

```
pip install -e ".[dev]"
python -m paygate      # http://localhost:8080
pytest -q && ruff check src tests
```

Python 3.11, FastAPI, one static page. Nothing is stored.
