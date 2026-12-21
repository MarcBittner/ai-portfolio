# SOC case API workbench

A security-operations product has to turn what analysts complain about into API changes that do not break anyone. This workbench follows one such change end to end on invented data: read the analyst feedback, call the tenant-scoped API that ships it, check a schema change for breakage, and review a code change with checks a model cannot overrule.

**Live:** https://soc-case-api-workbench-demo.tanglement.ai

## Try it (about 3 minutes)

1. **Read the feedback.** Press **Read the notes**. A model labels eight customer notes; a keyword reader runs beside it and disagreements are marked. Code ranks the themes by how many customers ask. Press **Write the feature brief** on the top one.
2. **Call the API.** Press the six calls in order. Another customer's alert is a 404, a group close closes four alerts, and the same request sent again closes nothing twice.
3. **Check an API change.** Press each of the four proposed changes. Renaming a field is marked breaking and names the clients that read it; an optional new field is safe.
4. **Review a code change.** Press each of the three diffs. Four checks decide the merge gate. The model writes the comment; it is thrown away unless it cites exactly the failing checks and does not call a failing change good.

## Why it is built this way

- **Code decides, the model reads and writes.** Ranking, the breaking-change verdict and the merge gate are ordinary tested code.
- **Tenant isolation is the first rule.** Every route needs the tenant header, every query filters on it, and another tenant's record is a 404 so its existence is not revealed.
- **Retries are safe.** A group close needs an idempotency key; the same key returns the first result.
- **Honest about the model.** The page says which tier answered, and says when none did.

## Technical details

Python 3.11, FastAPI, pydantic, one static page, in-memory state per browser session, no database.

```
pip install -e .[dev]
uvicorn socapi.api:app --port 8080
pytest -q && ruff check src tests
```

- `api.py`: the `/api/v1` routes (alerts with cursor pagination, group close, cases) and the demo endpoints. The OpenAPI contract is at `/docs`.
- `contract.py`: snapshots the published schemas and diffs a proposed change against them; the baseline is built from the running app, so it cannot drift from the code.
- `review.py`: the four diff checks (tenant named on every store access, tenant dependency on every route, response model on every route, a test in the change) and the check on the model's comment.
- `feedback.py`: model and keyword labelling, ranking, the feature brief. `LLM_GATEWAY_URL` points at any OpenAI-compatible endpoint; with none set the keyword reader and code do everything.

Limits: the diff checks are text patterns on added lines, not a static analyser. Schema comparison covers field presence, type and requiredness only. The data is synthetic and resets with each browser session.
