# Engagement margin and change control desk

For the person who answers for a client's IT project: what it will earn at the end, which work is outside the statement of work and has no change order, which finished milestones cannot be billed yet, and what the steering committee has to decide.

**Live demo: https://engagement-margin-desk.demo.tanglement.ai**

Three made-up engagements (fixed fee, milestone billing, time and materials). All data is made up. No AI model is called: the rules are in `engine.py`. Nothing is stored: the browser holds the actions you took.

## Try it

1. Read the forecast margin of the first engagement.
2. Press **Raise change order** on X1, then **Approve**. The margin moves.
3. Copy the steering committee report.

## Run

```
pip install -e ".[dev]"
pytest -q
uvicorn margin_desk.api:app --port 8080
```

## Claims and checks

See `docs/claims.md`.
