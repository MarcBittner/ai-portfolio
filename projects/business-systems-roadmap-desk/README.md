# Business systems roadmap desk

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A drug company getting ready to sell its first product has ten requests for finance, HR, legal,
procurement and compliance systems (ERP, HRIS, contract management, travel and expense and more),
a yearly budget, a few project leads and vendor contracts that renew on their own dates. This tool
places the requests into a two-year roadmap and says whether the systems are ready by launch.

**Live demo: [business-systems-roadmap.demo.tanglement.ai](https://business-systems-roadmap.demo.tanglement.ai)**

All data is invented. It is a planning aid, not a compliance determination.

## Try it

1. Press **Take the guided tour**.
2. Press **Reclaim unused licences**: seats paid for and not used join the budget and the launch date holds.
3. Untick the ERP upgrade: everything that depends on it leaves the plan.
4. Press **Copy the brief** for the one-page summary for executives.

## How it places work

Requests the launch needs, and what they depend on, go first; the rest follow by value per dollar.
Each starts in the first quarter where its dependencies are finished, a project lead is free and the
year's money is left. A controlled system takes one more quarter for testing and sign-off. The order
is greedy, so it can miss the best possible mix.

## Run it

```sh
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn desk.api:app --port 8080
```
