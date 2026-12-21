# design-system-agent-bridge

A design system that an AI agent can use without guessing. It shows three things a design-systems engineer builds when design work has to reach production code through agents such as Claude Code and a Figma MCP server.

**Live:** https://design-system-agent-bridge.demo.tanglement.ai. All components, tokens, Figma trees and feedback items are sample data.

## Try it (about three minutes)

1. **Readable by agents.** Open the first tab. The score is how much of each component's metadata a tool can read: description, prop and enum documentation, accessibility notes, an example, known tokens, a replacement for anything deprecated, and the name used in Figma. The gaps are listed per component. Press *Ask the MCP server* to see the same data come back over MCP (`POST /mcp`, JSON-RPC `tools/list` and `tools/call`) and open `/llms.txt`.
2. **Figma to React.** Pick *Checkout (drifted)* and press *Map to React*. The deprecated button is rewritten to its replacement, a variant spelled `Secondary` is flagged with the right value, colours that are not tokens point at the nearest token, and a component that does not exist is reported rather than invented. *Booking card (clean)* maps with no findings.
3. **Office hours queue.** Rank the feedback from engineers and designers by teams reached times severity per engineer-day, and see what fits the days you have.

## Technical details

- TypeScript on Node 22, no framework, no runtime dependencies besides the compiler. `src/registry.ts` holds the component metadata, tokens, the readiness check and `llms.txt`; `src/figma.ts` the node-tree mapper; `src/mcp.ts` the MCP tool server; `src/feedback.ts` the ranking.
- The MCP endpoint answers `initialize`, `tools/list` and `tools/call` with five tools. Tool errors come back in-band with `isError: true`; unknown methods return JSON-RPC `-32601`.
- Mapping rules: instance names resolve through the component name or its Figma aliases (`Button/Primary/Large` resolves to `Button`); deprecated components are replaced and their props translated; enum props are validated against the registry; colour drift is the nearest token by RGB distance.
- Not modelled: a live Figma file, the real component library, and the model that would sit between the Figma tree and the JSX. The mapper is deterministic on purpose, so an agent's output can be checked against it.
- `npm test` builds and runs `node --test`. Container: `PORT` (default 8080), `GET /health`.
