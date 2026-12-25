# Claims

- "Passages are filtered by role before an agent drafts." | src/gkdesk/knowledge.py:100 | ran T4 as customer: security runbook not returned
- "Disagreeing figures stop the answer." | src/gkdesk/knowledge.py:122 | ran T3: withheld with retention 3 vs 5
- "Connector writes pass an approval step." | src/gkdesk/runtime.py:53 | Write without approval and approver "" refused; approve with no approver field wrote; redraft of an approved item then approve gave a second side effect
- "The model's wording is not what gets sent." | src/gkdesk/agent.py:87 | stubbed model reply with the same digits, approved: side effect body was the rule text
- "The eval gate fails when a guard is off." | src/gkdesk/agent.py:257 | ran eval: permissions off 55% and 4 leaks, conflicts off 82%
- "Drafts come from fixed rules that join sentences and fill templates." | src/gkdesk/agent.py:86 | ran all six tickets without a model
- "Six sample events that start support, invoice or renewal agents" | src/gkdesk/data.py:77 | ran T1 to T6
- "11 golden questions, with two guards you can switch off" | src/gkdesk/data.py:98 | ran eval: 11 rows
- "Answers two metrics and runs typed SQL" | src/gkdesk/warehouse.py:9 | asked for issued and revoked counts
- "It needs 90% accuracy and no leaked passage." | src/gkdesk/agent.py:257 | read the gate line
- "It does not protect the raw table: a comma join, brackets or backticks read it, including its invented email addresses." | src/gkdesk/warehouse.py:52 | ran those three statements: emails returned

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on a local run.
- A real model gateway: the model path was run with a stubbed reply.
- `./run.sh serve`: the app was run with uvicorn directly on another port.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
