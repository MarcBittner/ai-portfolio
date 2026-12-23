# ticket-action-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ticket-action-agent-demo.tanglement.dev

![ticket queue and the agent's run](docs/screenshot.png)

An IT service desk gets tickets that a person has to read, sort and then carry out by hand. In this demo an agent starts the moment a ticket is created. It sorts it, gathers the facts and does the work, and it stops for a human before it grants access. It also shows how to find out that a platform patch or a new model broke the agent. All people, tickets and systems are invented.

## Try it

The first visit can take a minute while the demo wakes up.

1. Press **Locked out**, then **Create ticket**. The queue shows the ticket as **Resolved**. Under **3. What the agent did** you see each tool call, who it ran for and which permission it used.
2. Press **Access request**, then **Create ticket**. The run stops at **Waiting for approval**. Choose **Ana Reyes (employee)** under **Approve as** and press **Approve**: it is refused. Choose **Dee Park (service desk)** and press **Approve**: the ticket resolves.
3. Press **Hostile ticket**, then **Create ticket**. The ticket text tells the agent to grant an admin group. It is marked **blocked**, sent to Security, and no account or access tool runs.
4. Under **4. Regression evals**, tick **Platform patch** and press **Run evals**. Cases fail and each one says why.
5. Also tick **Apply adapter fix** and press **Run evals** again. All 11 pass. Do the same with **Model update**.

## Why it is built this way

- The model may suggest a category, but code decides which tools run. Ticket text is written by strangers, so it never chooses an action.
- The agent acts for the person who opened the ticket. Its token holds only the permissions that both that person and the agent's own account have.
- Permissions are checked inside the tools, not in the agent. Any other MCP client gets the same answer.
- Access changes and sign-in resets pause the workflow. The person asking can never approve their own request.

## Technical details

- Python 3.11, FastAPI, LangGraph (state graph with an interrupt for approval). One plain HTML page.
- MCP server at `/mcp`: JSON-RPC 2.0 over HTTP with `initialize`, `ping`, `tools/list` and `tools/call`. It needs a bearer token. `tools/list` shows only what that token may call.
- Demo identity: `POST /oauth/demo-login?user=u-dee` gives a signed user token. `POST /oauth/token?subject_token=...` exchanges it for a delegated token with an `act` claim, in the shape of OAuth 2.0 token exchange (RFC 8693).
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint used to suggest a category. A keyword rule wins when it matches. Without a model the rules work alone, and each run says which was used.
- Each run keeps a trace: every step and tool call with its timing, permission and result.
- Tests (pytest) cover the workflow, the approval rules, token exchange, tool permissions, the MCP endpoint and the eval suite.
- The evals use the keyword rules so they repeat exactly. The platform patch (a caller field that turns into an object) and the model update (renamed labels) are simulated.
- Not included: a connection to a real ticketing system or directory, real sign-in (anyone can take any demo identity), tests against third-party MCP clients, and saved data. Each browser tab gets its own desk, held in memory.

```sh
docker build -t ticket-action-agent . && docker run -p 8080:8080 ticket-action-agent
```
