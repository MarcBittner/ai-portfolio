# Squad change board

A board for a small squad working inside a client's product. Every change is a card: a new feature, a redesign, a removal or a bug fix. The backend enforces the rules a careful senior engineer would: a removal cannot start while other live features still need the feature, a bug cannot go to review without a named regression test, and cards move one column at a time. A velocity chart turns shipped points into a days-to-clear forecast.

## Try it (about 3 minutes)

1. Open the board. In Backlog, move **Retire SMS reminders (email only)** to Doing. The board refuses and names what still needs it: the reminder digest email.
2. Move **Retire the legacy CSV export** through Doing, Review and Shipped. Nothing depends on it, so it ships and the feature list shows it as not live.
3. In Doing, name a test on **Double booking when two people click the last slot**, then move it to Review and Shipped. The calendar loses its open bug and today's velocity bar grows.
4. Add your own change with the form, press **End the day** and read the new forecast.

## Why it is built this way

The risky part of changing a live product is the thing you did not know depended on what you touched. The dependency check, the test-before-review rule and the forecast live in one small Python module (`board.py`) that the React front end only displays, so the rules are tested without a browser.

## Technical details

- Backend: Python 3.11, FastAPI, in-memory state (resets on restart or with **Reset demo**). `GET /health`, `GET /api/state`, `POST /api/items`, `/api/items/{id}/move`, `/api/items/{id}/tests`, `/api/next-day`, `/api/reset`. Rule violations return HTTP 409 with the blocking feature names.
- Frontend: React 18 built with Vite, served as static files by the same container.
- Forecast: remaining points divided by the mean of finished days (the current day is excluded).
- Tests: `pytest` covers removal blocking, test-before-review, column order, velocity maths and the API; `ruff check src tests`.
- Container: one image, non-root, listens on `$PORT`, 128 MB.
