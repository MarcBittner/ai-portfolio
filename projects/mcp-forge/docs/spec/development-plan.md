# mcp-forge Development Plan

## v0.1.0 (this release)
- [x] Port the four tools in-process with typed inputs and outputs
- [x] MCP server, stdio and streamable HTTP
- [x] MCP client sessions (stdio, in-memory, HTTP)
- [x] Agent loop with native tool calling (Anthropic, OpenRouter/Ollama) and offline planner
- [x] FastAPI app with `/mcp` mounted, request cap, UI with trace timeline
- [x] Tests: tool units, MCP round trip over stdio / HTTP / memory, agent, wire formats, security, live smoke

## Next
- [ ] Optional bearer-token auth on `/mcp`
- [ ] MCP resources and prompts alongside tools
- [ ] Screenshot capture for the README
