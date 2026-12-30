# CRE discovery to rollout desk

A small tool for running an AI engagement with a property lender or investor: stakeholder notes become testable problems (or the question still to ask), the problems are ranked, the first gets a technical brief, and go-live checks plus measured results produce the note for the executive meeting.

All data is made up. No AI model is called: the notes are read by plain rules (`engine.py`), which know four tasks and a few ways of stating time and volume ("9 hours per deal", "14 deals a month", "6 hours a week"). Nothing is stored.

## Run

```
pip install -e ".[dev]"
pytest -q
uvicorn discovery_desk.api:app --port 8080
```

## Claims and checks

See `docs/claims.md`.
