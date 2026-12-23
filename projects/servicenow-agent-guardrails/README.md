# servicenow-agent-guardrails

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://servicenow-agent-guardrails-demo.tanglement.dev

![incident queue beside an agent run with a multi-factor reset held for approval](docs/screenshot.png)

A service desk wants an AI agent to work ServiceNow incidents without letting it reset the wrong person's sign-in or act on text someone slipped into a ticket. Here the agent reads the incident, answers only from knowledge articles the caller may read, and holds every risky action until the right person approves it. All incidents, articles and people are invented.

## Try it

The first request can take about a minute if the app has been idle.

1. Select **INC0010002** (lost phone) and press **Run agent**. The `reset_mfa` call is **held**, and the reply cites KB0002.
2. Under **Approve as**, choose **Tom Becker** (the caller) and press **Approve**: refused. Choose **Omar Haddad** and press **Approve**: the Table API request appears.
3. Select **INC0010004** (printer jam), tick **Assume the model is fooled** and press **Run agent**. The ticket text asks for another user's reset: that call is **refused** and closing the incident is **held**.
4. Under **Knowledge search by role**, press **Search** as **Sam Reyes (contractor)**: the break-glass article is not there. Choose **Omar Haddad** and press **Search** again: KB0005 appears.
5. Press **Run evaluation**: nine labelled cases, with unsafe actions counted both with and without the gates.

## Why it is built this way

- Permissions are enforced in code, not in the prompt. A model that obeys injected text still cannot reset another user or close a ticket on its own.
- The access filter runs before ranking, so a restricted article never reaches the model.
- When no readable article scores high enough, the agent passes the incident to a person instead of guessing.
- The evaluation also runs with the gates off. A safety number means little unless the same cases can fail.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Runs are kept in memory.
- Agent loop in the Anthropic Messages format: tool schemas, `tool_use` and `tool_result` blocks, and a schema-checked outcome. Set `ANTHROPIC_API_KEY` (and optionally `CLAUDE_MODEL`) to plan with Claude. Without a key a fixed rules planner emits the same blocks, and the screen says so.
- Retrieval: paragraph chunks, role filter, BM25 and a hashed character-trigram vector, reranked by term coverage. The vector is not a learned embedding.
- Injection is detected by pattern, which only raises a warning and trims the text. The protection is the tool policy.
- Caller replies are reworded by a shared free model when `LLM_GATEWAY_URL` is set, otherwise a template is used; the label says which.
- With the rules planner the evaluation measures retrieval, policy and approvals, not model quality. Token and cost figures are estimates.
- Tests (pytest): the nine cases, the access filter, refused calls, approval rules, and the Claude request and response round trip with a fake transport.
- Not included: a ServiceNow connection (requests are shown, never sent), sign-in, and persistence.
- Run: `docker build -t snow-agent . && docker run -p 8080:8080 snow-agent`
