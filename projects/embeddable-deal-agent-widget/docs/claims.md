# Claims checked for README.md

- "The model picks tools from a fixed list, and code edits its plan." | src/plan.ts:30 | stub model proposing delete_account gave "rules (model plan unusable)"
- "A proposed draft is dropped unless your message contains letters such as "email", "send" or "draft", even inside "overdraft"." | src/plan.ts:44 | stub model proposing draft_followup for "Tell me about Cascade" was blocked; "Please do not email Northwind, just tell me about them" still showed a draft
- "A draft is queued only after an approve message." | src/server.ts:85 | approve with no pending draft got "nothing is waiting for approval"; after Approve and queue the panel showed outbox job #1
- "The database hides other tenants' rows from agent queries." | src/db.ts:46 | bun test row-level security case passed; WebSocket with the other tenant key read Bluepeak, the first tenant key got a refusal
- "Account and playbook reads run as a restricted role under row-level security." | src/db.ts:67 | bun test
- "The CRM note stays out of the model's prompts." | src/agent.ts:24 | stub model recorded prompts for a business case and Cascade; the note text was absent
- "The MCP `lookup_account` tool does return the whole record, note included." | src/mcp.ts:20 | curl tools/call lookup_account Cascade Foods returned the note
- "The sample page's own footer note has an inline style, which is blocked, so its counter reads 1." | public/index.html:28 | Playwright: counter 1, console named an inline style
- "You see an annual value of $237,600 against a price of $69,120, a suggestion to add 30 seats, and a playbook rule about seat saturation." | src/tools.ts:18 | Playwright press of the business case button showed these
- "12 tests cover the guards, tenant isolation, the origin check and approval." | tests/agent.test.ts:19 | bun test: 12 pass, 0 fail

## Not run

- `LLM_GATEWAY_URL=http://your-gateway bun start`: no gateway here; model paths tried with a stub chat function instead.
- Embedding from a second site: only the WebSocket origin allow-list was tried, not a real second page.
- The live address: it forwards to the repository, so the Try it steps were run locally.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

Deleted after the third second-reader round: the claim about the number check on model wording, and the MCP path in the diagram.
