# Golden path MCP desk

A platform team's "golden path" is only useful if engineers, and now their coding agents, actually take it. This app publishes one as tools: ask for a new service in plain English and get a working repository; hand it a change and it says whether the change is safe; ask how delivery is going and get the numbers.

**Live:** https://golden-path-mcp-desk.demo.tanglement.ai. All teams and data are made up, and nothing is created in any cloud account.

## Try it in three minutes

1. **Ask the platform.** Press **Run** on *New export service*. The page shows which tool was chosen, who chose it (a model or the built-in rules), the call that was sent, and eight files: a Go service and test, a Dockerfile, ECS Fargate Terraform with a CloudWatch alarm, a pipeline with a review step, instructions for coding agents and the agent connection file.
2. Try *Public payment webhook*: a load balancer, a queue with a dead-letter queue and a tighter availability target appear. Try *A request to refuse*: no tool runs.
3. **Review a change.** Press **Run review gate** on the risky sample. It blocks a wildcard permission, an open network rule, a removed test and a comment telling AI reviewers to approve.
4. **Scorecard.** Delivery and developer experience figures for teams on and off the golden path, and the next platform investment ranked by payback.
5. **Connect an agent.** Copy the one-line command to add this server to Claude Code, or press the button to call it from the page.
6. **Eval.** Results for each class, with the cases it gets wrong.

## Why it is built this way

- **The agent proposes, code decides.** A model may pick the tool and fill in its arguments. The call is used only if it matches the built-in reading of the request, passes the tool's schema, and does not widen exposure or invent a name.
- **The review verdict never comes from a model.** A model only words the advice, so text hidden in a change cannot talk the gate into approving it.
- **One path, three users.** The page, a coding agent and a pull-request pipeline all use the same functions.
- **A platform is a product.** The scorecard ties adoption to delivery numbers and to what to build next. The figures here are generated; the comparison shows the method, not a result.
- **It works with no model.** The page says so when that happens.

## Run it

```bash
cd projects/golden-path-mcp-desk
pip install -e ".[dev]"
uvicorn goldpath.api:app --port 8080     # open http://127.0.0.1:8080
pytest -q
python -m goldpath.evaluate              # exit 1 below the floors
claude mcp add --transport http golden-path http://127.0.0.1:8080/mcp
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway to have a model plan calls and word advice.

## Technical details

Python 3.11, FastAPI, one static page, no database.

- `mcp.py`: Model Context Protocol over streamable HTTP, stateless, with `initialize`, `tools/list` and `tools/call` for `scaffold_service`, `review_change` and `delivery_scorecard`.
- `scaffold.py`: the template. Names are restricted to lower-case letters, digits and dashes before they reach any file. The six exposure and storage combinations were checked with `terraform validate`, and the Go service with `go vet` and `go test`, when this was written; the project's own tests do not run those tools.
- `review.py`: reads a unified diff and applies the rules (wildcard IAM, internet-open ingress, credentials, public storage, removed tests, text aimed at AI reviewers, floating versions, code without tests). It is line-based: a credential split across two strings gets through, and the eval lists that miss.
- `agent.py`: the rule planner and the checks on a model's proposed call.
- `metrics.py`: deployment frequency, lead time, change failure rate and time to restore over eight weeks of seeded history; investments ranked by engineering cost divided by hours saved.
- `llm.py`: the gateway client. A reply stating a number that is not in the facts is replaced by a template.
- The generated pipeline posts the pull request's diff to `POST /api/review` at the address in the `PLATFORM_URL` repository variable and fails on `block`.
- `/mcp` and the API take no authentication, which suits a public demo with made-up data and not a real platform.
