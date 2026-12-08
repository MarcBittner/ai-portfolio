# mcp-forge Specification

## Purpose
Demonstrate native tool use with the Model Context Protocol: a real MCP server, an MCP client,
and an agent that drives a routed LLM through native tool calling, with an offline fallback.

## Requirements
- R1: MCP server (`mcp` SDK) with stdio and streamable HTTP transports, four tools: `redact_pii`,
  `scan_prompt`, `extract_fields`, `score_answer`; JSON-schema inputs, structured outputs.
- R2: Agent loop: list tools, send as native tool definitions, execute via MCP client, return a trace
  (thought, tool, args, result, tokens, latency per step).
- R3: LLM routing: local Ollama, Anthropic `tool_use`, OpenRouter free `tool_calls`, deterministic
  offline planner; a call never raises.
- R4: API: `/run`, `/tools`, `/providers`, `/health`, `/examples`, `/mcp`; static UI with dark/light,
  About, Engine Diagnostics, trace timeline, connect-your-client panel, three guided tasks.
- R5: Security: schema-validated args; no tool echoes a detected secret; max 6 tool calls per run;
  64 KB request cap.

## Conventions
CONV-1 offline by default (`./run.sh setup && demo && test`, no keys); CONV-2 no secrets in the repo;
CONV-3 `run.sh` entrypoint; `tests/test_live_smoke.py` is opt-in, `tests/test_security.py` always runs.

## Non-goals
Authentication on `/mcp`, persistent sessions, tools with side effects.

## Dependencies
`mcp>=1.12,<2` (v2 renames `FastMCP`), `fastapi`, `uvicorn`, `pydantic`, `jsonschema`.
