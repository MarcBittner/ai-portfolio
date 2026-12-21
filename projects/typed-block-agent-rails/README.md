# typed-block-agent-rails

[![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/typed-block-agent-rails-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/typed-block-agent-rails-ci.yml)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178c6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/node-22-339933?logo=node.js&logoColor=white)](https://nodejs.org/)

An online-community product is built from typed blocks: discussions, courses, events, payments, directories. A team that wants
AI coding agents to extend it needs two things: a way to decide what to build next, and rails that refuse a bad change with a
reason the agent can act on. This demo shows both on an invented community space.

Live: https://typed-block-agent-rails-demo.tanglement.dev

## Try it (about 3 minutes)

1. **Scope.** Press Rank requests. Four host requests are ranked by value × confidence ÷ effort and cut to a smallest slice. Lower
   the effort budget to 8 and the video request and the bundle price drop to "later".
2. **Agent task: add a workshop.** Run "Add a paid workshop event". Round 1 invents a prop and is refused at the block-schema gate.
   Round 2 has a date in the past and is refused by a rule. Round 3 is merged.
3. **Agent task: stay in scope.** Run "Simplify the space by removing payments". The agent tries to remove a block outside its
   task and is refused at the scope gate; it retries inside its scope.
4. **Your own change.** Leave `remove pay-1` in the box and check it: the paid course needs a payment block, so the change is refused
   by a rule that spans blocks. Change the operation and check again.
5. **MCP.** Press the last button: the same rails answer as tools over JSON-RPC at `/mcp`.

## Why it is built this way

- **Types carry the structure.** Each block's props are described once; the TypeScript type is inferred from that description.
- **Gates run cheapest first** and each refusal names the path, a code and a message, so an agent can fix it in the next round.
- **A refused change never touches the space.** Changes are applied to a copy and checked before they count.
- **The agents are scripted** so a run is the same every time. Nothing here calls a model; the point is the rails.

## Technical details

Node 22, TypeScript (strict), one process, no runtime dependencies. `src/check.ts` (small functional validators and `Infer`),
`src/blocks.ts` (block registry), `src/rails.ts` (shape, scope, schema and invariant gates), `src/tasks.ts` (scripted agent
rounds), `src/scope.ts` (ranking), `src/mcp.ts` (JSON-RPC tools: `list_blocks`, `get_space`, `propose_change`). `npm test`
builds and runs `tests/rails.test.ts` with `node --test`.
