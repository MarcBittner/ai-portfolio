# Prize intake desk

One competition submission seen by four people: the competitor (rule-by-rule pre-screen with quoted sentences, and a
rules assistant that cites a rule or hands the question to staff), the judge (suggested scores with evidence, recusal,
a required note when the judge differs by two or more), mentor matching with conflicts blocked, and staff intake.

The competition, teams and people are made up. No AI model is called: written rules do the work, so every result can
be checked. Python 3.11 and FastAPI on the server, React 18 (vendored, no build step) in the browser. State is held in
memory per visitor.

```
pip install -e '.[dev]'
pytest
uvicorn prizedesk.api:app --port 8080
```
