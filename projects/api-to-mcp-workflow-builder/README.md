# api-to-mcp-workflow-builder

The first week of a customer launch, as a small working app. A fictional equipment-rental company has a REST API. The app reads its OpenAPI spec and turns each operation into an MCP tool. You type one plain-English request, such as "when an order is more than 2 days late, open a high priority ticket and email the account manager". It becomes a workflow that is checked against the tool schemas, run against a signed webhook event, tested with a second account, and packaged as a reusable kit. Whatever the API is missing is written up for the engineers who own it.

**Live:** https://api-to-mcp-workflow-builder.demo.tanglement.ai (fictional customer, fictional data)

## Try this (about 3 minutes)

1. **Tools from the API.** Six tools were generated from the spec, each with a schema, a read or write mark and the scope an app user needs. Below them is what the spec itself lacks: no idempotency key on writes, no pagination on lists, no status-change event.
2. **Prompt to workflow.** The first example is loaded. Press *Build the workflow*: a trigger, a condition (`days_late > 2`) and four tool steps, with every argument and data reference validated. Press *Something the API cannot do*: it refuses to guess, says what is missing, and logs a product gap. Tick the model box to ask the shared free model for its own plan; the page says which model answered and shows the validator's verdict. A plan that does not validate is thrown away.
3. **Signed webhook + dry run.** Send a valid event: the signature is checked, then the workflow runs through a real MCP client with writes simulated. Send a tampered event or replay one an hour later: both are rejected before anything runs. Tick *approve writes* to apply the writes to a throwaway copy of the data.
4. **Second-account test.** The same workflow runs as three app users. The customer's own user passes. A different tenant gets 404 on the first record. A read-only user gets 403 on the first write.
5. **App kit + gaps.** The workflow, the tools and scopes it needs, a sample event, the access-test result, a launch checklist and the gaps list, as one JSON file the next customer can start from.
6. **Eval.** Planner accuracy per class, the validator against deliberately broken plans, signature checks and access checks, with a pass/fail gate.

## Why it is built this way

- **Code decides, the model proposes.** The offline planner is plain rules. A model plan is accepted only if every tool, argument, enum value and data reference checks out against the generated MCP schemas.
- **Writes are the careful part.** Write tools are marked, need their own scope, run as a dry run first, and are applied only on approval.
- **Record access is tested, not assumed.** A second tenant and a read-only user are part of the flow before launch.
- **Honest limits.** The offline planner knows three patterns and misses reworded requests (0 of 3 paraphrases in the eval). That is shown on the Eval tab, not hidden.

## Run locally

```bash
cd projects/api-to-mcp-workflow-builder
./run.sh setup && ./run.sh serve    # http://127.0.0.1:8040
./run.sh test
./run.sh eval
./run.sh mcp                        # the generated MCP server over stdio
```

## Technical details

- Python 3.11, FastAPI, the official `mcp` SDK (low-level `Server`). One static page, no build step.
- `tools.py` turns OpenAPI 3.1 operations into MCP tool definitions (JSON schema from parameters and request body, read/write by HTTP method, scope per operation) and finds spec gaps. `server.py` serves them; each call validates its arguments with `jsonschema`, then runs against an in-memory, tenant-scoped backend (`backend.py`) that returns 403 for a missing scope and 404 for another tenant's record.
- `workflow.py` holds the workflow model (trigger event, optional `when` conditions, steps with `{{event.x}}` and `{{steps.s1.x}}` references), the validator, and the runner. The runner opens an in-memory MCP client session to the generated server, so a dry run exercises the same protocol path as a real agent.
- `signing.py` is HMAC-SHA256 over `timestamp.body` with a 300-second tolerance, checked in constant time.
- `planner.py` has three templates with slot extraction (threshold, customer id, tier) and an abstain path for operations the API lacks. `llm.py` calls the shared gateway (`LLM_GATEWAY_URL`, OpenAI-compatible); tiers other than a hosted model are labelled in the UI.
- The tenant isolation and signature checks run on the offline path, so the eval needs no model and no network.
- The generated MCP server runs over stdio (`./run.sh mcp`) or in memory; the web app uses the in-memory transport to stay inside one container.
- Container: non-root, `$PORT`, `GET /health`, 256 MB.
