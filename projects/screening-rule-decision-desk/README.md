# Screening rules desk

Driver applications ranked by editable decision rules, with the reasons for every outcome.

**Live demo:** https://screening-rules-desk.demo.tanglement.ai

All applications are made up. This is a demo, not hiring or legal advice.

- Change a threshold and see which applications move, compared with the starting rules.
- Hard stops (licence class, years licensed, failed test, recent serious violation) are separate from points.
- "Measure queries" loads the same 60 applications one query per row (121), with `prefetch_related` (3) and from cache (0).

Django with Django REST framework. This copy uses SQLite and the in-memory cache; it does not run PostgreSQL or Redis.

| Endpoint | Does |
|---|---|
| `GET /api/rules` | starting rules and their limits |
| `POST /api/screen` | ranked queue under the rules sent; a wrong value returns 400 naming the field |
| `GET /api/applicants/<ref>` | one application's facts |
| `POST /api/queries` | query counts for the three ways of loading |

## Run

```
pip install -e ".[dev]" && pytest -q
uvicorn screendesk.asgi:app --app-dir src --port 8080
```
