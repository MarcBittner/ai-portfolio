# agency-ai-use-board

An agency wants to use AI in many offices at once. Someone has to know where it is used or planned, whether each use fits the
agency's technology, and what the review board should decide. This demo does that for a made-up agency with twelve AI uses.

- **Landscape**: counts, and the same job being built by more than one office.
- **Inventory**: filter by office, stage and result, or add a use.
- **Review packet**: each finding in plain words, what closes it, and a named decision. A blocker cannot be approved, and
  cannot be covered by a condition.
- **One page for leaders**: plain text, rebuilt from the inventory and the decisions.
- **Guided tour** of the five parts.

No AI model is called: the findings come from the written rules in `src/aiboard/rules.py`. The NIST AI RMF function on each
rule is this demo's own mapping. The server stores nothing; the browser holds the inventory until the page is closed.

## Run

```sh
pip install -e '.[dev]'
uvicorn aiboard.api:app --app-dir src --port 8080
ruff check src tests && pytest -q
```

FastAPI and a single page with no build step. All data is made up.
