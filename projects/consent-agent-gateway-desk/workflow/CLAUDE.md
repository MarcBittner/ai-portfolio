# Consent platform: project context

Rails API + React SDK. The consent decision must be identical in the browser and on the server.

## Rules that never bend
- GPC (`Sec-GPC: 1`) turns advertising off wherever `honor_gpc` is true. A change that weakens it needs a second reviewer.
- Agents act through the MCP server only, with a per-agent token. Never give an agent a database credential.
- No customer data in prompts, tests or fixtures: the PreToolUse hook (`bin/guard`) blocks keys, card numbers and SSNs and redacts emails.
- Destructive tools (`delete_subject`) need a human approval ticket. An agent cannot create one.

## How to work
- Plan in `plans/`, then use the `consent-change` skill to draft, run the policy gate, then publish.
- Run `bin/rails test` before every commit. A new tool ships with its row in the authorization eval.
