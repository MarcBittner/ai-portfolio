# Prior auth change desk

A small tool for one question a healthcare team faces: which step of a prior authorization workflow should change,
and how to ship that change so that people can check it. All data is made up. It is not medical advice.

Live demo: https://prior-auth-change-desk.demo.tanglement.ai

1. Ranks six workflow steps from a logged case table (SQLite). Clinical judgement stays with a person.
2. Reads a clinic note into facts. Each value quotes the note; a model's value that is not in the note is dropped.
3. Signed tokens for two roles. Only the nurse reviewer approves, and the server re-checks the criteria.
4. Twenty labelled notes gate a new reader version, with rollback.

Python, FastAPI, React 18 (no build step; its licence is beside the files). The written rules are the default
reader; the language model is optional and needs `LLM_GATEWAY_URL`. The two roles are open to every visitor so
the check can be tried: this is not a user sign-in.

## Run

```
pip install -e ".[dev]"
uvicorn priorauth.main:app --app-dir src --port 8080
pytest
```
