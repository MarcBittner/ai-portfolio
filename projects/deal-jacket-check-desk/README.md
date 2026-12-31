# Deal jacket check

Before a car deal goes to a lender: read the buyer's documents, compare them with the credit application,
run the deal math and list what to collect. **Every person, lender, guideline and document is made up.**
It is a demo, not a credit decision.

Live: https://deal-jacket-check.demo.tanglement.ai

## What you can do

- Pick one of four deals, or edit any value or document line, and check again.
- See each finding with the line it came from and the guideline passage retrieved for it.
- Add a model reading, or a reply written to be wrong: a quote that is not in the document is rejected.
- Search the lender guidelines.
- Take the guided tour.

## How it works

| Part | File |
|---|---|
| Field reading, cross-checks, deal math (rules, no model) | `src/dealjacket/check.py` |
| Retrieval: TF-IDF cosine over guideline passages (not a neural embedding model) | `src/dealjacket/guides.py` |
| Model second reading with quote checks; it can add a finding, never remove one | `src/dealjacket/model.py` |
| SQLite log of rule names and outcomes, in memory | `src/dealjacket/store.py` |
| REST API | `src/dealjacket/api.py` |

The model reading goes to the gateway named in `LLM_GATEWAY_URL`. Without it, or when no model answers,
the page says so and shows the rules result. The documents are typed text: there is no OCR.

## Run

    pip install -e ".[dev]" && pytest
    uvicorn dealjacket.api:app --app-dir src --port 8080

## API

`GET /api/deals` · `POST /api/check` · `GET /api/guides?q=&lender=` · `GET /api/log` · `GET /health`
