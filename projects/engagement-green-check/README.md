# Green status check

For the person who owns a client's AI build: every milestone says green. This tests each one against its dates, hours, test run, client sign-off, dependencies and the statement of work, gives the question to ask and the next step, drafts the weekly client sync and lists what is missing before the build is handed over to ongoing work.

**Live demo: https://engagement-green-check.demo.tanglement.ai**

All data is made up. No AI model is called: the rules are in `engine.py`. Nothing is stored.

## Run

```
pip install -e ".[dev]"
pytest -q
uvicorn green_check.api:app --port 8080
```

## Claims and checks

See `docs/claims.md`.
