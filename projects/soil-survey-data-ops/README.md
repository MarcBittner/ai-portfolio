# Soil survey data ops

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://soil-survey-data-ops.demo.tanglement.ai

A small field-data system shown the way a team owns a production service: the application, the pipeline and
monitoring around it, and an AI reviewer for the changes that ship it.

## What to try (about 3 minutes)

1. **Field data app.** Pick a field. The map shows soil sample points shaded by organic carbon, and the table beside it
   shows the SQL-computed mean, range, carbon stock per acre and sampling density. Press "Set pH to 14" and save: the API
   rejects it. Save a valid sample and watch the map and the summary change.
2. **Pipeline and observability.** The six delivery gates, plus live request counts, error counts, mean latency and the
   last 25 requests with their ids. The same numbers are served at `/metrics` for a scraper; `/health` and `/ready` are the probes.
3. **AI change review.** Pick a sample diff (a string-built query, a skipped test, a clean change) and press Review. Code
   checks find the problems in the added lines and give a verdict. A model then explains the top finding.

## Why it is built this way

- The model never decides. Code finds the problems and the verdict; the model only phrases the top finding, and its reply
  is discarded for a template if it states a number that is not in the findings. The page says which one you are reading.
- Validation lives in two places on purpose: the API rejects bad input with a readable message, and the database
  `CHECK` constraints stop anything that gets around the API.
- One container, one process, a 128 MB memory cap, non-root, a health endpoint that answers before traffic.

## Technical details

- Backend: FastAPI, Pydantic v2, SQLite (in memory, reseeded on start) with foreign keys, indexes and CHECK constraints.
- Frontend: React 18, TypeScript strict, Vite; built in a Node stage and served by the API.
- Observability: request id header on every response (an incoming `x-request-id` is kept), Prometheus text format at
  `/metrics` with a latency histogram, counters by method, route template and status.
- AI: `POST {LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 70, visitor id forwarded. Without a gateway, on error or
  on an offline tier the deterministic template is used.
- Checks: `ruff check src tests`, `pytest -q` (8 tests), `npm run build` (tsc + vite). Run: `docker build -t soilops . && docker run -p 8080:8080 soilops`.
