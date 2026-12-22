# typed-block-agent-rails

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/typed-block-agent-rails-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/typed-block-agent-rails-ci.yml)

Live: https://typed-block-agent-rails-demo.tanglement.dev

![a coding agent refused twice and accepted on the third round](docs/screenshot.png)

An online community product is built from blocks such as courses, events and payments, and its team wants AI coding agents to change them without breaking anything. This demo ranks the next features and refuses bad changes with a reason the agent can act on. The community is invented.

## Try it
1. Press **Rank requests**. Four requests are ordered by value for effort. Set **Effort budget** to 8 and press it again: the bundle price moves to **later**.
2. Choose **Add a paid workshop event** and press **Run the agent**. Two rounds are refused (an invented field, then a past date) and the third is merged.
3. Choose **Simplify the space by removing payments** and run it. Removing the payment block is refused as outside the task.
4. Press **Check the change** with the prefilled `remove pay-1`. It is refused because a paid course needs a payment block.
5. Press **Call tools/list and propose_change** to see the same checks offered as MCP tools.

## Why it is built this way
- Each block's fields are described once, and the TypeScript type comes from that description.
- Cheap checks run first, and each refusal gives a path, a code and a message.
- A change is applied to a copy, so a refused one never touches the live space.
- The agents are scripted, so every run is the same. No model is called.

## Technical details
- TypeScript (strict) on Node 22, one process, no runtime dependencies besides the compiler.
- `src/check.ts` (validators), `blocks.ts` (block registry), `rails.ts` (shape, scope, schema and cross-block rules), `tasks.ts` (scripted agents), `scope.ts` (ranking), `mcp.ts` (JSON-RPC tools at `/mcp`).
- Tests (`npm test`) cover each refusal gate, that refused changes leave the space untouched, the scripted tasks, MCP and ranking.
- Not included: a real model, saved spaces, sign-in.

```sh
cd projects/typed-block-agent-rails && docker build -t typed-block-agent-rails . && docker run -p 8080:8080 typed-block-agent-rails
```
