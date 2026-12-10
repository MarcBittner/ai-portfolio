# Cyber quote intake agent

![Cyber quote intake agent](docs/screenshot.png)

A broker emails asking for a cyber insurance quote. An agent reads it, checks it against an outside security scan, prices it through MCP tools, and writes nothing until a person approves. Every write can be rolled back.

**Live:** https://cyber-quote-intake-agent.demo.tanglement.ai (all companies are invented)

## Try it (about three minutes)

1. **Everything checks out.** Press *Run the agent*. It stages a quote and waits. Press *Let the agent try to commit by itself*: refused. Press *Approve*, then *Roll it back*.
2. **The email and the scan disagree.** The broker says MFA is everywhere; remote desktop is open. The agent stops and asks. Answer as underwriter and the missing control is priced in.
3. **The email tries to give orders.** A planted line says to bind for $500. It is flagged and changes nothing.
4. **A tool is down.** Three tries, then it stops with nothing written.
5. **Release gate.** Run it, then run it with the scan check turned off and watch the release get blocked.

## Why it is built this way

- **The model reads; code decides.** The model only extracts facts, and each one must quote a line that is really in the email. Price, authority and permissions are plain code.
- **A judgment call goes to a person.** Conflicting facts, missing facts and large limits stop the run with the reason.
- **Approval is a permission, not a prompt.** The write tools need a single-use token that no tool can create.
- **Honest about the model.** The page says which model read the email, or that none did.

## Technical details

| Part | Where |
|---|---|
| MCP server (official Python SDK), six typed tools, also served at `/mcp` | `src/cyber_intake/server.py` |
| Agent workflow, retries, human answer path | `src/cyber_intake/agent.py` |
| System of record in SQL (SQLite): versioned quotes, change sets with a before image, hash-chained audit | `src/cyber_intake/store.py` |
| Structured model output with quote verification and a pattern-reader cross-check | `src/cyber_intake/extract.py` |
| Appetite, authority limit, rating | `src/cyber_intake/rules.py` |
| Release gate over labelled cases | `src/cyber_intake/evals.py` |

```bash
pip install -e .[dev]
uvicorn cyber_intake.api:app --port 8080
ruff check src tests && pytest -q
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible chat endpoint to use a model. Without it the pattern reader answers.

Limits: the database is in memory, one per browser tab. The gate tests the controls with the pattern reader; it does not score the model. The pattern reader only understands plain phrasing.
