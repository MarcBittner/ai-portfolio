# spec-to-agent-task-planner

![Written spec to a safe plan for coding agents](docs/screenshot.png)

Teams that let coding agents build real parts of a product start from a written spec. This page takes a spec (requirements with the files they touch, what each needs, and how to tell it is done) and produces a plan: tasks for agents, in dependency order, with parallel waves. A model proposes the split; code checks it before any agent would start, and rejects a plan that would let two agents edit one file at once, skip a dependency, touch a file the spec never named, or let an agent edit a migration. Starting the agents is simulated.

**Live:** https://spec-to-agent-task-planner.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **CSV export.** Press "Run it": four tasks in two waves. The button waits for the endpoint, the tests wait for the endpoint and the writer. Press "Start the agents (simulated)".
2. **Status column.** The migration is a protected path, so it is assigned to a human and the plan adds a review step before merge.
3. **Shared router.** Two requirements that look independent both edit one file; the plan runs them one after the other.
4. **Circular spec and untestable requirement.** No plan: the spec is sent back to a human with the reason. Agents are not started on a spec that cannot be checked.
5. **Bad proposals.** Six wrong plans (a cycle, a missed requirement, an invented file, a skipped dependency, a parallel edit, an agent on a migration). Each is rejected with the reason.

## Why it is built this way

- The expensive failure with coding agents is not a bad line of code, it is two agents colliding or building on something not yet built. Those are checkable before a single agent runs.
- The model does the judgment-heavy part (how to split); code owns the properties that must always hold.
- A spec that is circular or has no acceptance criterion gets no plan, because an agent cannot know it is done.

## Run it locally

```bash
cd projects/spec-to-agent-task-planner
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Checks** (`domain.py`): task ids unique; dependencies exist; graph acyclic; every requirement covered; tasks use only files their requirements name; each spec dependency is a path in the task graph; any two tasks sharing a file are ordered; `migrations/` and `infra/` go to a human.
- **Waves:** the verified graph is layered topologically; tasks in one wave have no path between them.
- **Baseline:** one task per requirement, plus an ordering edge wherever two tasks overlap on a file.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
