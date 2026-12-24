# Claims checked for README.md

- "It is blocked: GL consolidation would finish 20 minutes late." | src/jobgate/policy.py:72 | Pressed the sample on localhost: 06:20, 20 minutes after 06:00
- "Turns a sentence into operations from a list of five" | src/jobgate/operations.py:8 | Read the list
- "Eight jobs with owners, start, finish, deadline and dependencies" | src/jobgate/scheduler.py:34 | Schedule table on localhost has eight rows
- "The two MCP tools, and a run of 13 labelled changes" | src/jobgate/evals.py:7 | Pressed both buttons on localhost: two tools, 13 of 13
- "The MCP tools offer no approval." | src/jobgate/api.py:160 | pytest test_mcp_offers_no_way_to_approve; read tools list
- "The separate HTTP decision route trusts the approver name it is sent, so a client that can reach it can approve." | src/jobgate/api.py:97 | Called decide with the string finance-controller: applied
- "A model draft is compared with the request." | src/jobgate/planner.py:88 | pytest test_model_draft_that_strays_is_rejected
- ""Make the dashboard start at nine" accepted a draft of 02:00." | src/jobgate/planner.py:88 | Ran plan() with a stubbed model reply: draft accepted
- "Deadline findings are raised for jobs that have a deadline." | src/jobgate/policy.py:69 | Read the code: deadline findings need a deadline
- "The gate recomputes finish times and blocks a missed deadline or a dependency loop." | src/jobgate/scheduler.py:87 | pytest eval cases; samples on localhost
- "If the schedule changed since the check, approval is refused and the change must be proposed again, even when the other change was unrelated." | src/jobgate/service.py:87 | pytest test_approval_of_an_outdated_check_is_refused
- "The chain is not signed and lives in memory, so removing the newest entries, or rewriting the last one with a new hash, goes unnoticed." | src/jobgate/audit.py:26 | Read verify(): it walks only the entries present
- "an agent may only use operations granted to it, on its own team's jobs." | src/jobgate/policy.py:30 | Pressed Not your job: scope and ownership block
- "Unless blocked, a person is needed for an operation on a money job, a finish moved to under 30 minutes before its deadline, more than three operations, a removed dependency or a switch that takes a job out of the night." | src/jobgate/policy.py:36 | Read the code; money and slack findings seen on localhost
- "One change holds up to 10." | src/jobgate/service.py:30 | Read the code
- "each page load gets its own state, and up to 200 are kept." | src/jobgate/api.py:16 | Read the code; pytest test_visitors_do_not_share_state
- "A reply with null content fails the request." | src/jobgate/llm.py:63 | Fake gateway sent content null: HTTP 500

## Not run

- Try it on the live address: this session's network refuses it. The steps were run on localhost with no model gateway, so the model checkbox was disabled; model drafts were tried with a stubbed reply.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

None.
