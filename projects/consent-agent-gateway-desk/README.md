# Consent agent gateway: letting AI agents reach a consent platform safely

A consent banner decides what a visitor's browser may track. If an AI agent can edit it, one wrong call can switch off a legal opt-out signal for every visitor in California. This app shows how to expose a consent platform to agents (external ones like Claude, and internal ones) so that each call is authenticated, authorized, annotated, logged and reversible, and how a team keeps Claude Code itself from leaking customer data.

Live: https://consent-agent-gateway-desk-demo.tanglement.ai

Everything in it, tenants, visitors and records, is invented.

## Try it (about three minutes)

1. **Agent tools** lists the tools agents get, the scope each needs, and the safety hints (read-only, destructive, idempotent) plus how to undo each.
2. **Ask an agent**: pick "Release agent" and press the sample *Turn off GPC for California and publish it*. The first call stages the change. The second is stopped by the publish gate, because a visitor sending the Global Privacy Control signal would still be tracked for advertising.
3. Pick "External assistant" and ask *Export the records for sub_1042*: its token has no export scope, so the call is denied before anything runs. Then pick "Support agent": it can export, but the email address comes back masked. Only the privacy agent sees it.
4. Ask *Delete subject sub_1042* as the privacy agent. It is refused until you tick the human approval box. An agent cannot tick it.
5. **Versions and rollback** shows the draft, what a visitor would get under the live and the draft config, and a rollback button.
6. **Claude Code guardrails** shows the context file, skill, MCP config and hook a team would share, and lets you scan a paste for keys, card numbers, SSNs and emails.
7. **Eval** shows the authorization table and the guard's labelled cases, including two it gets wrong.

## Why it is built this way

- **The model advises, code decides.** A model turns a sentence into tool calls. Calls to tools that do not exist are dropped, and each remaining call goes through the same authorizer as a direct API call. With no model the page says so and uses keyword rules.
- **Authorization is a fixed order of checks**: the tool exists, the token has the scope, the token's tenant matches, destructive tools carry a human approval, the agent is under its rate limit. Each check is shown.
- **Publishing is gated by the consent rules themselves.** The gate runs the visitor resolver with GPC on in every region and refuses a config where advertising can still be on.
- **Rollback is a new version**, so history is never rewritten.
- **The guard is a real hook** (`bin/guard`), the same code the page uses.

## Technical details

- Ruby 3.3, Rails 8.1, Hotwire, SQLite in `/tmp`. One container, non-root, `GET /health`.
- `POST /mcp` speaks a minimal MCP-style JSON-RPC (`initialize`, `tools/list`, `tools/call`) with one bearer token per agent. `tools/list` returns only the tools the token's scopes allow, with `readOnlyHint`, `destructiveHint` and `idempotentHint` annotations. Destructive tools cannot be approved over this endpoint.
- `app/services/authorizer.rb` (checks), `executor.rb` (tool bodies; personal data masked unless the token has `pii:view`), `consent_resolver.rb` and `publish_gate.rb` (opt-in, opt-out and notice regions, GPC), `planner.rb` (model call at 220 tokens, JSON validated).
- `lib/sensitive_guard.rb`: regexes for AWS keys, secret assignments, SSNs and emails, and Luhn-validated card numbers; high severity blocks, email is redacted. `workflow/` holds the sample `CLAUDE.md`, `.claude/settings.json` hook, a skill and `.mcp.json`.
- Limits: the guard misses obfuscated text ("ana at example dot com") and secrets with no `key=` shape; the rate limit counts calls in the demo database; tokens are fixed public demo values; the model call goes to `$LLM_GATEWAY_URL/v1/chat/completions`.

```
bundle install
bin/rails test
bin/rails db:prepare eval
LLM_GATEWAY_URL=http://localhost:8080 bin/rails db:prepare server
```
