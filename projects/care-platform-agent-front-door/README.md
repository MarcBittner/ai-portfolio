# Care platform agent front door

One front door for every AI agent at a company that builds software for long-term care homes. Each request is checked for who the agent is, which tools (MCP) it may use, which model may see the data those tools return (diagnoses and medication count as the most sensitive class), whether the team can pay for it, and whether the job got done. A routing change comes with a written decision record.

**Live:** https://care-platform-agent-front-door.demo.tanglement.ai (a made-up care-software company, synthetic data)

## Try this (about 3 minutes)

1. Press **Missed care reminder**. The care agent reads the reminder history over MCP. The record holds a resident's name and a medication task, so the answer is routed to the in-house lane only. Open **exactly what the model received** to see identifiers removed.
2. Press **Failing pull request**. The shared CI triage skill makes sure the diff is read as well as the log. No personal data, so the cheapest lane that passes the quality floor takes it.
3. Press **Coding agent asks for a resident's medication**. The tool call is refused: that agent has no grant for resident records.
4. Press **Team over budget**. Refused before any model is called.
5. Take the **fast** lane down and run the pull request again: it fails over. Take **in-house** down and run the care reminder: it fails closed, and nothing is sent elsewhere.
6. Propose each routing change. Two are blocked, with the cases that failed; one passes. Each result ends in a **decision record** you could paste into a design review.
7. Show the scorecard. The team with the most model calls finishes the least work.

The page names the model that wrote each answer, and says so when the offline rules did instead.

## Why this fits an AI platform architect

The job of an AI platform architect is to build the foundation other teams build agents on: model access, an MCP layer, evaluation, observability and responsible-AI controls, plus the decision records that explain the trade-offs. This demo is that foundation in miniature, on healthcare data:

- **Model gateway:** routing is a pure function of task, data class and which providers are up.
- **MCP integration layer:** a JSON-RPC MCP server with a bearer token per agent; grants are enforced there, not by the model.
- **Evaluation gate:** a routing change runs labelled cases (privacy, eval floor, grants, redaction, grounding) before it ships.
- **Decision records:** the gate result is written as context, decision, reasons and consequence.
- **Responsible AI:** diagnoses and medication never leave the in-house lane; an answer that states a number missing from its evidence is discarded.

## Why it is built this way

- **The platform decides, the model proposes.** Grants, routing and budgets are plain code, so a confused or manipulated model cannot widen them.
- **Data class is re-read after every tool call.** A harmless question can pull back sensitive data; routing on the question alone would leak it.
- **A routing change ships like code.** It runs the labelled cases first, including with each provider down, and a blocked change names what it breaks.
- **Cost per finished task is the number.** Call counts reward noise.

## Run locally

```bash
cd projects/care-platform-agent-front-door
./run.sh setup
./run.sh serve     # http://127.0.0.1:8061
./run.sh test
./run.sh eval
```

## Technical details

- `policy.py`: pattern-based data classes (internal, resident PII, PHI), redaction, and routing as a pure function of (task, data class, lanes down).
- `tools.py`: agent identities and an MCP server (JSON-RPC 2.0: `initialize`, `tools/list`, `tools/call`) at `POST /mcp`, with a bearer token per agent.
- `runtime.py`: budget, route, plan, tool calls, route again, answer. An answer that states a number missing from its evidence is discarded.
- `evaluate.py`: labelled cases, the gate a proposed change must pass, and `decision_record`.
- Live text comes from the shared `llm-gateway` (`LLM_GATEWAY_URL`); without it the rules answer, and tests and eval run that way.
- Simulated: lane prices, latency, outages, eval scores per lane, the 30-day history and all tool data. A real platform would measure the scores with its own eval sets.
- Limits: pattern classification misses free-text descriptions of a condition; demo tokens stand in for workload identity (OIDC); state is in memory, one session per browser cookie.
- Derived from the `agent-platform-front-door` demo; this variant changes the domain, the data classes and adds the decision record.
