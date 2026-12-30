# Factory go-live readiness desk

A factory moves onto one platform. Its records are loaded into SQL tables, checked, fixed with the
confirmation of the person who knows the part, and the desk answers Go or No-go.

The shop, its parts, orders and people are invented. No real company or system is connected.

**Live demo: [factory-golive-readiness-desk-demo.tanglement.dev](https://factory-golive-readiness-desk-demo.tanglement.dev)**

## Try it

1. Read the decision: No-go, seven blockers.
2. Press a confirm button on one card: its check clears and the go-live note updates.
3. Press **Confirm all fixes**: Go.
4. Compare on-time delivery, yield and safety counted the factory's way and the common way.

## How it works

- `records.py` holds the records as the factory's systems and spreadsheets have them.
- `core.py` has eight checks and six metric queries, all plain SQL, shown on the page. Each request
  builds a fresh SQLite database and applies the confirmed fixes, so no visitor data is kept.
- Limits: one made-up shop, fixes written in advance, no file upload and no ERP connector.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn golive.api:app --app-dir src --port 8080
```
