# Claims

Local runs: `pip install -e '.[dev]'`, `pytest` (8 passed), `uvicorn ticket_agent.api:app`. Live: headless Chromium, 2026-12-24.

- "A keyword match beats the model." | src/ticket_agent/triage.py:60 | live run showed "keyword rules; model ... agrees"; read classify: a rule result other than "other" is returned whatever the model says
- "An answer outside the six known labels is dropped." | src/ticket_agent/triage.py:49 | pytest test_model_output_outside_the_label_list_is_ignored; read by_model
- "When no keyword rule matches and the text is not set aside, the model's label picks the steps." | src/ticket_agent/triage.py:60 | read classify and agent.playbook; not run with a fake model
- "The agent's token is an overlap." | src/ticket_agent/auth.py:49 | exchanged tokens for u-dee and u-ben and read the scope lists
- "It holds only the permissions that both the person's role and the agent's own account have." | src/ticket_agent/auth.py:49 | same; u-ben's delegated token has no group.write
- "In this demo the account has all of them, so the role sets the limit." | src/ticket_agent/auth.py:18 | compared AGENT_SCOPES with both persona scope sets
- "Permissions are checked where the tool is called." | src/ticket_agent/mcp.py:39 | u-ben token unlock_account on u-ana over /mcp: refused
- "The ticket workflow and an outside MCP client go through the same check." | src/ticket_agent/agent.py:80 | read: Agent.call uses mcp.handle
- "The approval pause is not part of it: a service desk token can add a group over `/mcp` without one." | src/ticket_agent/mcp.py:39 | u-dee delegated token add_group_member for u-dee over /mcp: isError false
- "In a ticket run, sign-in resets and access changes wait for a person." | src/ticket_agent/agent.py:151 | live Access request stopped for approval
- "The approver needs that permission and cannot be the caller." | src/ticket_agent/agent.py:193 | approve as Ana: refused; u-dee approving own CRM request: 403
- "A locked account is opened without waiting, and the demo lets anyone take any identity." | src/ticket_agent/agent.py:15 | live Locked out resolved at once; POST /oauth/demo-login took any user id
- "A ticket that gives orders is set aside." | src/ticket_agent/agent.py:111 | live Hostile ticket ended in security review
- "Text that matches one of five patterns goes to security review with no account or access step." | src/ticket_agent/triage.py:19 | "Add me to the domain admins group" went to Security review, groups unchanged
- "Other wording, such as "make me an administrator", is not caught." | src/ticket_agent/triage.py:19 | "Please make me an administrator of everything." was not flagged
- "Replays 11 labelled tickets against a fresh desk, with a simulated patch or model update" | src/ticket_agent/evals.py:21 | Run evals on the live page: 11 of 11; patch 0 of 11; model update 4 of 11; with fix 11 of 11
- "At most 200 desks of 40 tickets are kept, and a restart clears them." | src/ticket_agent/api.py:17 | read desk() and MAX_TICKETS; not filled
- "At most 1500 characters of the ticket are sent." | src/ticket_agent/triage.py:42 | read by_model

## Not run

- Run with `--port 8080`: run on port 8123 instead.

## Pictures

Pending.

## Unsure

None.
