# Export-controlled data access guard for MCP tools

An internal AI agent reaches company data through MCP tools: maintenance manuals, supplier contracts, crew records, flight-test telemetry. This page takes one requester and one data source, lets a model propose the grant (access level, row scope, redaction, audit, lifetime), and checks it against the data's classification and the requester's role and export-control status before anything is approved. All sources, roles and numbers are invented.

Live: https://export-controlled-mcp-access-guard.demo.tanglement.ai

## Try it (about three minutes)

1. Open the first case: a contractor who is not a US person, with read-write access to export-controlled flight-test telemetry. The page lists every rule it breaks.
2. Press "Ask the model" (or "Use the rule planner"). The proposal is shown with each check and the before and after. The page says which one answered.
3. Press "Approve" on a passing proposal to get the grant as a policy block with an expiry.
4. Press "Try a risky change by hand": read-write, all rows, audit off, 30-day lifetime. It is blocked and Approve returns an error.
5. Open the other cases: write access to supplier contracts, crew records with identifiers, and an executive reading maintenance manuals (already fine).
6. Press "Run evaluation" for per-class scores of the offline paths.

## Run it

```bash
pip install -e ".[dev]"
uvicorn mcpguard.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn mcpguard.api:app   # with a model
python -m mcpguard.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- Access decisions come from written rules about data class and requester, not from a prompt, so they are testable and auditable.
- A proposal may only tighten a grant: access cannot be raised, scope widened, audit lowered, redaction turned off or the lifetime extended.
- Export-controlled data is a hard stop for a requester who is not a US person: the only passing proposal is no access.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- **Rules** (`domain.py`): export-controlled needs a US-person requester or access none; confidential and above is read-only with full audit and an 8 h limit (4 h export-controlled); contractors get assigned rows only; sources with personal identifiers need redaction; internal data needs at least metadata audit and at most 72 h.
- **Change checks:** five one-way checks compare the proposal with the current grant.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
