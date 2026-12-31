# Wellness agent onboarding desk

A small agent runtime for two made-up wellness operators, written in TypeScript on Node.js 22 with no runtime packages.

Live: https://wellness-agent-onboarding.demo.tanglement.ai

1. **Data.** A stand-in CRM export goes through the ingestion checks. Every row is taken, joined or held, with its reason; a person settles held rows.
2. **Agent.** A customer's message runs through the tools and guardrails. Each step (state, tool and arguments, policy passage, guardrail) arrives over a WebSocket.
3. **Client setup.** A second client starts from the first one's parts and changes only settings. The page counts what was reused and what was new.
4. **Release.** Eight fixed conversations per client; a failing one stops the release and names the setting that broke it.
5. **Audit.** The visit's events as a JSON-lines file.

All businesses, people and records are made up. No language model is behind it: `src/planner.ts` stands in the model's place and names tool calls through the same interface. Nothing is sent anywhere.

## How it is put together

| File | Part |
|---|---|
| `src/parts.ts` | tools, guardrails, checks, states, policy wording: shared by every client |
| `src/clients.ts` | each client's settings, export and signed-off conversations |
| `src/agent.ts` | the runtime: screen, identify, retrieve, rule, act, confirm |
| `src/ingest.ts` | the ingestion checks |
| `src/store.ts`, `src/cache.ts` | one in-memory SQLite database and one policy cache per visitor |
| `src/evals.ts` | the release gate |
| `src/ws.ts` | a small WebSocket server (RFC 6455, short text frames) |

## Run

    npm start          # http://localhost:8080
    npm install && npm run typecheck && npm test && npm run eval

## Limits

State lives in memory and is gone after a restart; 60 visits are kept at once. Messages are at most 300 characters. The planner reads only the phrasings it was written for and passes everything else to a person. The health screen is a word list, not a medical classifier.
