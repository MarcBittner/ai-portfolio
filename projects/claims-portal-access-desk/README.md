# Claims portal access desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claims-portal-access-desk.demo.tanglement.ai)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)

A claims portal has to let claimants, employers and staff work from the same records while each
sees only what they should. This small app shows that rule working, in the terms Power Pages uses:
web roles, table permissions with Contact, Account and Global scope, and pages written in Liquid.

**Live demo: [claims-portal-access-desk.demo.tanglement.ai](https://claims-portal-access-desk.demo.tanglement.ai)**

All people, claims and employers are made up. It runs on Python's standard library and does not
connect to Power Pages, Dataverse or Entra: sign-in is a picker, and the Liquid is a small subset.

## Try it

1. Press "Guided tour", or pick a person in "Signed in as".
2. File a claim as Dana and attach a document.
3. Sign in as Rita and try to approve CLM-1042.
4. Under "Table permissions", make the common mistake and run the check.

## Where to look

- `src/portal/model.py`: `allowed` is the one place access is decided; the business rules and upload checks are beside it.
- `src/portal/templates/`: the Liquid pages.
- `tests/test_portal.py`: the rules, tried over HTTP.

## Run it

```
PYTHONPATH=src python3 -m portal.server   # http://localhost:8080
pip install -e ".[dev]" && pytest -q
```
