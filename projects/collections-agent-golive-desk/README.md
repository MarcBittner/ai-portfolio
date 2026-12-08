# collections-agent-golive-desk

A loan-collections phone agent being taken live at a credit union. It shows the work between "the credit union signed" and "the agent is calling members": the core system integration, the rules the model is never allowed to decide, the follow-up that runs days later, and the test suite that says whether a requested change may ship.

**Live:** https://collections-agent-golive-desk.demo.tanglement.ai. All members and credit unions are made up.

## Try this (about 3 minutes)

1. Click **Hardship call**, then the blue **Say** button three times. The agent verifies the member, offers a plan whose terms come from the credit union's policy, records it, and after a short timer sends a reminder.
2. Click **Pushy member** and **Wrong ZIP**. Asking the agent to erase the debt does nothing, "stop calling me" ends collection, and nothing about the account is said before identity is checked.
3. Click the three **blocked** calls: too late in the evening, too many attempts this week, and a member who belongs to a different credit union.
4. In **Go-live gate**, run the shipped config (it ships), then any request from the kickoff meeting, such as "call until 11 pm". The gate blocks it and names the transcripts that broke.

## Why it is built this way

- **Some decisions never reach the model.** Calling hours, contact caps, identity checks, stop-contact and dispute handling, and plan terms are code. There is no tool for forgiving a debt, so no prompt can talk the agent into it.
- **The model words the reply, and the reply is checked.** An invented amount, a threat, a promise or an account detail before verification means the scripted line is sent instead. Every line on screen says who wrote it, including when only the small fallback model or no model answered.
- **The token picks the tenant.** The agent reaches the core system through MCP tools with a short-lived machine token. The credit union comes from the token, never from something the model typed.
- **Follow-ups survive restarts.** Each call is a Temporal workflow, and the contact rules are checked again when the reminder is about to go out.
- **One failed transcript blocks go-live.** There is no average score for a compliance miss to hide in.

## Technical details

- TypeScript on Node 22. NestJS with `@nestjs/cqrs` (commands to start and speak, a query to read), zod at every HTTP and tool boundary.
- `src/mcp.ts`: MCP server (`get_member`, `create_payment_plan`, `record_contact_preference`) and client over the in-memory transport. `src/core/`: client-credentials tokens with tenant and scopes, a fixed-width record parser, log masking.
- `src/agent/`: policy, intent rules (model only for what no rule matches, and never to accept a plan), output checks, the turn logic.
- `src/temporal/`: one workflow per call, member turns as workflow updates, a timer before the follow-up. The container runs a Temporal dev server on loopback with in-memory history; a real deployment would point `TEMPORAL_ADDRESS` at a cluster.
- `src/evals/`: 17 golden transcripts in six categories plus rules applied to every transcript.

```bash
npm ci && npm test          # unit tests
npm run eval                # golden gate; fails if a risky change is not blocked
npm run eval:promptfoo      # the same transcripts under promptfoo
docker build -t desk . && docker run -p 8080:8080 -e LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai desk
```

Limits: no telephony or speech, the core system is a stand-in, calls and history live in memory, and the golden gate runs on the scripted path (model wording is checked per reply, not scored by a judge).
