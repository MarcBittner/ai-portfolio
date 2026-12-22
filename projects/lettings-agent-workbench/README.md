# lettings-agent-workbench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A lettings agency's repair messages, tenant offers and renewal replies, handled by one set of agent parts instead of three separate bots. Every run leaves a trace, a person approves what needs judgement, and no change ships until it passes an evaluation. All properties and people are made up.

**Live:** https://lettings-agent-workbench-demo.tanglement.dev (no sign-in; the first load can take a minute after it has been idle).

## Try it (about 3 minutes)

1. **Repair triage.** Run the radiator message and read the trace: safety stop, context, the model's structured reading, the code decision, the tool call.
2. Run the gas message. It goes to a person before any model is called.
3. **Tenant find.** Run the below-asking offer. The model only extracts figures; code does the affordability sum and holds it for approval.
4. In the queue, pick the outcome you think is right and approve. The tool call is sent once, and your correction becomes an evaluation case.
5. **Evaluate.** `v1` can ship. `v2-no-safety-stop` and `v3-full-auto` are blocked, with the cases and the step that let them through.

## Why it is built this way

- A workflow is a small definition: what to read, when to stop, how to decide, which tool. The third one (renewal reply) shows what adding a newly acquired agency's process takes.
- The model reads free text and nothing else. Money, policy and tool calls are ordinary code.
- Model output is checked against a schema, retried once with the errors, then handed to a keyword reader that says it is one.
- Context has a fixed budget, and the trace records what was dropped.

## Technical details

- TypeScript on Node.js 22, no web framework, no build step.
- PostgreSQL holds runs, step traces, the tool outbox and reviewer corrections. The container runs its own small PostgreSQL server unless `DATABASE_URL` points elsewhere, so the live demo's data resets when it is redeployed. Outside the container, with no `DATABASE_URL`, an embedded PostgreSQL (PGlite) is used.
- The outbox is keyed on (run, tool), so a repeated approval cannot send twice. The tools record the call; they contact nobody.
- Live reads go through an OpenAI-style gateway (`LLM_GATEWAY_URL`). The model that answered is named on each run. Evaluations use the offline reader, so they repeat exactly; they test the orchestration and rules, not the live model.

```
npm install
npm start          # http://localhost:8080
npm run typecheck && npm test && npm run eval
```
