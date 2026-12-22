# lettings-agent-workbench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lettings-agent-workbench-demo.tanglement.dev

![a tenant offer held for a person, with the trace of each step](docs/screenshot.png)

A lettings agency gets repair messages, offers from would-be tenants and replies about lease renewals all day. This demo handles all three with one set of parts, holds anything that needs judgement for a person, and tests a change before it goes live. All properties and people are invented.

## Try it

1. Under **1. Run a message**, leave **Repair triage** selected, press the message about the broken radiator, then **Run**. The trace lists each step: safety stop, context, what the model read, what the code decided and the tool call.
2. Press **I can smell gas near the cooker.**, then **Run**. It goes to a person before any model is called.
3. Choose **Tenant find: offer check**, press **We can pay £900 a month, combined income £41,000.**, then **Run**. The offer is below asking, so it waits at the approval gate.
4. Under **2. Waiting for a person**, leave the top item on **outcome is right** and press **Approve**. The landlord update appears under **Tool calls sent**. Choosing a different outcome records a correction, which joins your test cases.
5. Under **3. Evaluate before shipping**, press **Run evaluation** for `v1` (it can ship). Then run it for `v2-no-safety-stop` and `v3-full-auto`: both are blocked, with the cases that got through.

A live model can take a few seconds. The demo is shared, so you may see other visitors' items. Your corrections stay in your own browser session and do not change what others see when they run an evaluation.

## Why it is built this way

- A workflow is a small definition: what to read, when to stop, how to decide, which tool. Adding the renewal reply shows what taking on another team's process costs.
- The model only reads free text. Money, policy and tool calls are ordinary code.
- Model output is checked against a schema and retried once with the errors. If it still fails, a keyword reader takes over and the run says so.
- Context has a fixed size budget, and the trace records what was dropped.

## Technical details

- TypeScript on Node.js 22 with no web framework and no build step.
- PostgreSQL holds runs, step traces, the tool outbox and reviewer corrections (kept per visitor, by a session cookie). The container starts its own server unless `DATABASE_URL` is set, so data resets on redeploy.
- The outbox is keyed on (run, tool), so approving twice cannot send twice.
- Live reads go through an OpenAI-compatible endpoint (`LLM_GATEWAY_URL`), and each run names the model that answered. Evaluations use the offline reader so they repeat exactly. They test the rules and the flow, not the live model.
- Tests cover the safety stop, the retry and fallback, single send on approval, the release gate, the context budget and bad input.
- Not included: sign-in, and real messages or tool calls. The tools only record the call.

```sh
docker build -t lettings-agent-workbench . && docker run -p 8080:8080 lettings-agent-workbench
```
