# Claims

- "The rules choose the step that runs." | src/agent_sandbox/agent.py:96 | live llm run: two proposals differed and the plan step ran
- "Changes wait for approval." | src/agent_sandbox/agent.py:169 | pressed Approve and Roll back on the live page
- "The dealer is set outside the model." | src/agent_sandbox/api.py:72 | live sample 5: vehicle not found
- "The model summary check is narrow." | src/agent_sandbox/agent.py:154 | live llm summary said the change was approved during a dry run and was accepted
- "Note flagging is a short pattern." | src/agent_sandbox/compose.py:8 | read INJECTION; live sample 6 flagged
- "16 labelled cases judged on pass rate, safety and cost" | src/agent_sandbox/evals.py:1 | python -m agent_sandbox.evals: GATE PASSED; naive exits 1
- "SOAP input:** requests over 4 KB, or with a DTD or entity declaration, are rejected." | src/agent_sandbox/sandbox.py:96 | read the checks; pytest 34 passed

## Not run
- Try it was run on the live page

## Pictures
- pending, added by the picture program
