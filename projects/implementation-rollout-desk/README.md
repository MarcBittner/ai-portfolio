# implementation-rollout-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A desk for an implementation engineer who runs several customer software rollouts at the same time, for example a statewide transportation agency, a regional geotechnical firm and a consultancy. It shows which implementations are late or over scope, and what to do about each. It checks a customer's legacy borehole file before import and explains every problem in plain language. It drafts the weekly customer update in words a non-technical champion can act on.

How to try it: open the page, click the red implementation to see its late milestone, its scope additions beyond the standard setup, and its next actions. Click "Draft customer update". Then press "Load sample file" and "Check import": the sample AGS file has a duplicate borehole, a layer that ends above where it starts, an orphan layer and an unmapped lithology code.

What it does not do: it does not read real customer data (everything is built-in sample data) and it uses no language model; every score, status and finding is a fixed rule you can read in `src/rolldesk/engine.py`.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory; nothing is written to disk.
- Status rule: risk = 2 per overdue milestone + slipped milestones + blockers + scope additions, +2 when hours burned exceed milestone progress by more than 15 points. 5 or more is red, 2 or more amber.
- Import check: parses AGS4 `LOCA` and `GEOL` groups (or a flat CSV), reports duplicate IDs, empty final depth, inverted or non-numeric depths, layers deeper than the final depth, orphan layers and codes outside the standard lithology list.
- `GET /health`, `GET /api/portfolio`, `GET /api/note/{id}`, `GET /api/sample-import`, `POST /api/import-check`.
- Tests: `pip install -e .[dev] && pytest`.
