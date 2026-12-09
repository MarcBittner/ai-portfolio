# agent-platform-front-door

One front door for every AI agent in a company. Each request is checked for who the agent is, which tools it may use, which model may see the data those tools return, whether the team can pay for it, and whether the job got done.

**Live:** https://agent-platform-front-door.demo.tanglement.ai (a made-up family location app, synthetic data)

## Try this (about 3 minutes)

1. Press **Missed arrival alert**. The agent reads the alert history over MCP. The history holds a child's location, so the answer is routed to the in-house lane only. Open **exactly what the model received** to see names and coordinates removed.
2. Press **Failing pull request**. The shared CI triage skill makes sure the diff is read as well as the log. No personal data, so the cheapest lane that passes the quality floor takes it.
3. Press **Coding agent asks where a child is**. The tool call is refused: that agent has no grant for family data.
4. Press **Team over budget**. Refused before any model is called.
5. Take the **fast** lane down and run the pull request again: it fails over. Take **in-house** down and run the missed alert: it fails closed, and nothing is sent elsewhere.
6. Propose each routing change. Two are blocked, with the cases that failed; one passes.
7. Show the scorecard. The team with the most model calls finishes the least work.

The page names the model that wrote each answer, and says so when the offline rules did instead.

## Why it is built this way

- **The platform decides, the model proposes.** Grants, routing and budgets are plain code, so a confused or manipulated model cannot widen them.
- **Data class is re-read after every tool call.** A harmless question can pull back sensitive data; routing on the question alone would leak it.
- **A routing change ships like code.** It runs the labelled cases first, including with each provider down, and a blocked change names what it breaks.
- **Cost per finished task is the number.** Call counts reward noise.

## Run locally

```bash
cd projects/agent-platform-front-door
./run.sh setup
./run.sh serve     # http://127.0.0.1:8061
./run.sh test
./run.sh eval
```

## Technical details

- `policy.py`: pattern-based data classes (internal, member PII, restricted), redaction, and routing as a pure function of (task, data class, lanes down).
- `tools.py`: agent identities and an MCP server (JSON-RPC 2.0: `initialize`, `tools/list`, `tools/call`) at `POST /mcp`, with a bearer token per agent.
- `runtime.py`: budget, route, plan, tool calls, route again, answer. An answer that states a number missing from its evidence is discarded.
- Live text comes from the shared `llm-gateway` (`LLM_GATEWAY_URL`); without it the rules answer, and tests and eval run that way.
- Simulated: lane prices, latency, outages, eval scores per lane, the 30-day history and all tool data. A real platform would measure the scores with its own eval sets.
- Limits: pattern classification misses free-text descriptions of a place; demo tokens stand in for workload identity (OIDC); state is in memory, one session per browser cookie.
