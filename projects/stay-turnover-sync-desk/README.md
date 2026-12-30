# Stay turnover and sync desk

For someone running short-term rentals across several booking channels: take in the
bookings, see double bookings and turnovers that are too short, approve a priced fix for
each, and see the calendars update. A visitor can send their own booking.

**Live demo: [stay-turnover-sync-desk-demo.tanglement.dev](https://stay-turnover-sync-desk-demo.tanglement.dev)**

The homes, guests, channels, prices and costs are invented. No model is used and nothing a
visitor types is stored: the page sends its own additions and approvals with each request.

## How it is built

- Messages are taken in idempotently: a repeat is ignored, and so is an older version that
  arrives after a newer one.
- Code computes every cost. A fix runs only if its id, which carries the booking versions,
  still matches what is proposed now.
- Python and FastAPI, React and TypeScript.

## Run it

```
cd web && npm ci && npm run build && cd ..
pip install -e .
WEB_DIST=web/dist uvicorn staydesk.api:app --port 8080
```

## Test it

```
pip install -e '.[dev]' && pytest
cd web && npm test && npm run typecheck
```
