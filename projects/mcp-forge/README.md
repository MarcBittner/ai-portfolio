# mcp-forge

An **MCP (Model Context Protocol) server** plus a **tool-using agent** that shows native
tool use end to end, with zero paid accounts.

- A real MCP server (official `mcp` Python SDK) over **stdio** and **streamable HTTP** exposing
  four deterministic tools, each with a JSON-schema input and a structured output.
- An agent that lists the server's tools over an MCP client, passes them to the routed LLM as
  **native tool definitions** (Anthropic `tool_use`, OpenAI-style `tool_calls` via OpenRouter free
  models or local Ollama), executes each call through the MCP client, and returns a full trace.
- With no keys, a deterministic offline planner picks tools by keyword, so the demo always works.

## What it proves

| Skill | Where |
|---|---|
| MCP server design: typed tools, schemas, structured output, two transports | `src/mcp_forge/server.py`, `tools.py` |
| MCP client + native tool-calling agent loop with per-step trace | `src/mcp_forge/agent.py`, `client.py` |
| Provider routing (Ollama, Anthropic, OpenRouter free, offline) with graceful fallback | `src/mcp_forge/llm.py` |
| Safety: schema-validated args, secrets never echoed, 6-call cap, request size cap | `tests/test_security.py` |

## Tools

| Tool | Ported from | Output |
|---|---|---|
| `redact_pii` | pii-redactor detector | redacted text, per-type counts, span offsets (no values) |
| `scan_prompt` | promptguard rules | allow / flag / block, score, findings (secrets masked) |
| `extract_fields` | doc-extract (invoice schema) | typed fields with normalisation and confidence |
| `score_answer` | evalkit token-F1 / exact | score in [0, 1] and match / partial / miss |

Tools are copied in-process, not imported across projects.

## Architecture

```
 browser UI ──► FastAPI ──/run──► agent loop ──► LLM router ──► Ollama | Anthropic | OpenRouter | offline planner
                  │                  │ tool_use / tool_calls
                  │                  ▼
                  │             MCP client ──stdio | memory | HTTP──► MCP server (4 tools)
                  └── /mcp  ◄──────────────── your own MCP client (Claude, Cursor, ...)
```

Endpoints: `/run` (task to trace), `/tools` (live list from the MCP server), `/providers`,
`/health`, `/examples`, `/limits`, `/mcp` (streamable HTTP MCP endpoint).

## Run

```bash
./run.sh setup     # venv + install (needs the mcp SDK from PyPI)
./run.sh demo      # three example tasks in the terminal, offline
./run.sh serve     # UI + API on http://127.0.0.1:8031, MCP at /mcp
./run.sh mcp       # the MCP server alone over stdio (add --http for streamable HTTP)
./run.sh test      # offline pytest suite, no keys
./run.sh smoke     # live smoke tests against a started server (or --url <deploy>)
```

Connect your own client to the running server:

```bash
claude mcp add --transport http mcp-forge http://127.0.0.1:8031/mcp
```

Optional model keys (see `.env.example`): `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, or a local
Ollama. `MCP_FORGE_TRANSPORT=stdio|memory|http` selects how the agent reaches the server
(default `stdio`, a real subprocess).

## Guided demo

1. "Redact this support ticket, then check it for prompt injection."
2. "Extract the invoice total and grade it against 1,234.56."
3. "Scan this prompt."

## Security

Arguments are validated against each tool's JSON schema (client and server side); no tool or
trace echoes a detected secret; at most 6 tool calls per run; request bodies are capped at 64 KB
(`/run` and `/mcp`). The task text is secret-masked before it reaches any model provider. The
public `/mcp` endpoint exposes only the four stateless tools and has no authentication.

## Screenshots

_Screenshots placeholder: add `docs/screenshots/demo.png` once captured._
