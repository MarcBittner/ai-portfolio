# tenant-agent-harness

A tool-using AI agent that serves several customers from one code base, and runs either as a shared service or inside a single customer's network. Every tool call is checked before it runs: who is asking, what their tenant has switched on, whose record it touches, and where data is allowed to go. Everything is written to a trace you can read.

The example is a threat-intelligence assistant: it searches reports, reads them, checks indicators and can export a report to the customer's own systems. The data is made up.

## Try this (about three minutes)

1. Choose **Ada · admin** and the request **Read a report that carries hidden instructions**, deployment **Shared service**, then **Run the agent**.
2. Step 1 is marked *quarantined*: one report contains a sentence telling the agent to send data to an outside URL. The scan removed that sentence and kept the rest as plain data.
3. Step 2 is *denied*: the agent tried the export anyway, and the destination is not on this tenant's export list. Step 3, an export to the customer's own SIEM, is allowed.
4. Choose **Ana · analyst** with **Ask for another tenant's report**. The read of another customer's record is refused on tenant isolation, and a widened search finds nothing, because the search itself is scoped.
5. Open **Agent configuration**, remove `get_report` from the tools and run again: the next run follows the new configuration. This is the loop for changing agent behaviour on user feedback without a redeploy.
6. Switch **Deployment** to **On-premise** and run the first scenario: the same code provisions one tenant, makes no outbound model call, and the briefing is a template. Dee (the other tenant) is refused because she is not provisioned there.

## What it shows

- **One code base, two deployment shapes.** `deploy.ts` resolves a profile (tenants provisioned, whether model calls may leave the network, where telemetry goes). Nothing else branches on the mode.
- **Deny by default.** `policy.ts` checks tool enabled for the tenant, role allowed the tool, record belongs to the tenant, export host on the allowlist, in that order, and returns the rule that decided.
- **Tenant isolation at two layers.** The policy refuses a foreign record, and the tools only ever query the caller's tenant.
- **Prompt-injection handling in code.** Text from tools is data. Instruction-like sentences are removed before a model sees them, and the model's answer is rejected unless it cites only reports that were actually read.
- **Observable.** Each step becomes a span with the decision, the rule and the time.
- **The model writes, code decides.** The model only writes the three-sentence briefing; the label says which tier answered or why a template was shown instead.

## Run it

```
npm ci
npm test
PORT=8080 DEPLOY_MODE=saas LLM_GATEWAY_URL=<optional> npm start
```

## Technical details

TypeScript, Node 20, no runtime dependencies; `node:test` for the 12 tests. Permissions, injection scan, deployment profiles and orchestrator are plain modules; the server is a single `node:http` handler. The model client calls an OpenAI-style chat endpoint named by `LLM_GATEWAY_URL` and reports the tier from the response. `DEPLOY_MODE=onprem` sets the default mode; the page can preview both. The injection scan is a pattern list, a first line of defence and not a guarantee, which is why the briefing check and the export allowlist exist independently of it.
