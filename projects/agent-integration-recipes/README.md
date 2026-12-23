# agent-integration-recipes

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-integration-recipes-demo.tanglement.dev

![agent run with an expired token and a rate limit](docs/screenshot.png)

A developer building an AI agent has to connect it to the apps their users already work in. The hard part is what happens when sign-in expires, the app says slow down, or the user takes access away. This demo lets you break those on purpose, watch what the agent does, and take the working code with you. It also counts what builders hit and turns it into notes for the product team. All apps and data are invented.

## Try it

1. Type `Brief me on the support ticket before I reply` and press **Find a recipe**. The matching use case is selected, and the line below says whether a model or keywords matched it.
2. Choose **CRM** under **App**, tick **Expire the access token** and **Hit the rate limit**, then press **Run agent**. Each tool call is listed with the 401, the token refresh, the 429 and the retry.
3. Press **Copy code**. The script is a working MCP client pointed at your own sample workspace. It needs Node 20 or later and `npm install @modelcontextprotocol/sdk`.
4. Press **Write it up** for a short developer post built from the run you just did.
5. Tick **User removes access** and press **Run agent**. The run stops and asks for a reconnect, and **What builders run into** counts it.

The first request after a quiet spell can take up to a minute.

## Why it is built this way

- The tools sit behind a real MCP server, so the on-screen agent and your copied script use the same endpoint.
- Tokens stay on the server. The agent sees tool results and plain errors, so it cannot leak or misuse a token.
- A 401 is refreshed once and a 429 is waited out for the time the API gave. A removed grant stops the run, because retrying cannot fix it.
- A language model only picks which use case a request means. The steps of each use case are fixed code, so the code you copy is the code that ran.

## Technical details

- TypeScript on Node, the official `@modelcontextprotocol/sdk` over streamable HTTP, plain `node:http`, a small browser client with no framework.
- The four business apps and their token rules are simulated in memory. Each browser gets its own workspace. Data resets on restart.
- Tests (`npm test`): refresh and token rotation, rate limit wait, removed access, every use case over MCP, the copied script run as written, bad input.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, requests are matched by keywords.
- Not included: real third-party apps, a real OAuth consent screen, saved history. The history rows in the table are sample data.

The included Dockerfile serves it on port 8080. To run it from source:

```sh
npm ci && npm run build && npm start
```
