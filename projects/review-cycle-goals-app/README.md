# review-cycle-goals-app

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A working performance-review and goals feature, built the way a product team ships one: a React front end, a Python API, MongoDB underneath, one Docker image.

**Live:** https://review-cycle-goals-app-demo.tanglement.ai (nine made-up people in two teams, one open review cycle).

## What it shows

- **A feature owned from rule to screen.** The rules (goal weights stop at 100, a manager review waits for the self-review, a closed cycle is read-only, who may see whose goals) live in one Python module, `service.py`. The API only translates them to HTTP and the React page only shows the refusal text it gets back, so a rule is written once and cannot drift between layers.
- **Clean, reusable code.** One `api()` helper and a few small React components (goals, review box, summary, activity log) are reused for every role. The same review box serves the self-review and the manager review.
- **Usability and consistency.** Every refusal reads as a plain sentence in the same notice style; every write lands in an activity log; the page tells you which data store is behind it.
- **MongoDB in earnest.** Goals, reviews, people, cycle and audit are separate collections. The HR team summary is a real aggregation pipeline (`$lookup`, `$filter`, `$group`) over them.

## Try it (about three minutes)

1. Open the page as Ana. Drag a goal's progress, then add a goal with weight 50: it is refused because her weights would pass 100. Add one with weight 10 and it goes in.
2. Switch to Devon (a manager) and open Cy. The manager review is refused because Cy has not written a self-review. Open Ben and write his instead.
3. Switch to Cy: a two-word self-review is refused, a real sentence is accepted. Devon can now review Cy.
4. Switch to Hana (HR). Read the team summary, press **Close the cycle**, switch back to Ana: every edit is gone and the API refuses any write.
5. **Restore sample data** at the bottom puts everything back.

## Technical details

- `src/reviewcycle/service.py`: rules and Mongo queries. `api.py`: FastAPI routes, user taken from an `X-User` header (a demo stand-in for real sign-in). `static/app.js`: React 18 (vendored, no build step, `createElement` only). `store.py`: data access.
- **Store.** With `MONGO_URL` set it talks to a real MongoDB (`docker compose up` starts one). Without it, the hosted demo uses `mongomock`, an in-process Mongo-compatible store that resets on restart; the page and `/health` say so.
- Tests (`pytest`) cover the rules through the HTTP API: weight limit, ownership, visibility, review ordering, closed cycle, HR-only actions, the aggregation, the activity log.
- Run locally: `pip install -e '.[dev]' && PYTHONPATH=src uvicorn reviewcycle.api:app`.
