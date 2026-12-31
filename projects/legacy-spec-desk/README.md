# Legacy spec desk

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Rebuilding an old application starts with knowing what it really does. Comments go stale and some
behaviour lives outside the code. This tool reads legacy rules and a table definition into
requirements, cites the line behind each, replays each against recorded runs of the old system, and
packages only the ones that passed and that a person approved.

**Live demo: [legacy-spec-desk.demo.tanglement.ai](https://legacy-spec-desk.demo.tanglement.ai)**

All code and records are invented. No language model is called: the readers are written code. In a
real system a model would propose requirements and the same checks would judge them.

## Try it

1. Press **Take the guided tour**.
2. The comment "over 5000 need a director" is rejected by three recorded runs; the code line passes.
3. Two finance approvals in the records have no source line: they are listed as open questions.
4. Change a threshold in `rules.bas` and extract again.

## What it shows

- Specification extraction with a citation per requirement, and unreadable lines named.
- An evaluation gate: replay against recorded behaviour; a rule no run exercises does not pass.
- A run in five checkpointed steps, keyed by input, that resumes without redoing work.
- Agent tools with a grant list: read only, person ids masked, publishing left to a person.

## Limits

The rule form is small: `IF ... [AND ...] THEN REQUIRE|REJECT "..."`, and simple column constraints.
Checkpoints are held in memory and are lost when the demo restarts.

## Run it

```sh
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn specdesk.api:app --port 8080
```
