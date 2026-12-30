# Docket to claim desk

A month of construction field dockets becomes a progress claim against a schedule of values, plus a pay sheet. Each docket is checked first: unsigned, entered twice, no schedule line, wrong unit, or past the scheduled quantity. Held value is shown in dollars and each hold can be fixed on the spot. A foreman's text message can be turned into a docket; missing fields are asked for.

All data is made up, including the pay rules. They are not any real award or agreement.

## Stack

- `web/`: Next.js 16 (App Router, static export), React 19, TypeScript. All logic is in `web/lib/claim.ts` and runs in the browser.
- `src/claimdesk/`: a small FastAPI server for the built pages (`src/claimdesk/site/`, committed).
- `supabase/schema.sql`: the Postgres tables and row level security this would use. The demo does not connect to it.
- Messages are read by fixed rules, not by an AI model.

## Run

    cd web && npm ci && npm test && npm run build
    cd .. && pip install -e ".[dev]" && pytest && uvicorn claimdesk.api:app --app-dir src
