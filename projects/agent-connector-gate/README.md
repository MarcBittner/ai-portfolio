# Agent connector gate

An MCP-style connector for an AI agent. Every tool call is decided before it runs: allow, hold for a person, or deny.

Live demo: https://agent-connector-gate.demo.tanglement.ai

All data is made up. No model is called, no mail is sent, no money moves.

## What it does

- `POST /mcp/{session}`: JSON-RPC `tools/list` and `tools/call` with a bearer token.
- Per-customer limits: mail domain, refund limit, what happens after injected text.
- A page that carries instructions for the agent restricts sensitive tools for the rest of the session. The check is a short list of phrases: a signal, not a guarantee.
- Field errors say what to fix (401 reason, wrong argument by name).
- Each decision is hash-chained and exported as a JSON event line for a SIEM.
- Any call can be turned into a pytest that replays it.

State is held in memory and lost on restart.

## Run

    pip install -e '.[dev]'
    pytest
    PYTHONPATH=src uvicorn agentgate.api:app --port 8080
