# Claims

- "Traffic goes 5%, 25%, 50%, 100% and no approval is asked." | src/shipdesk/engine.py:7 | live demo C-101
- "Six checks, the approval rule and the step limits are plain functions." | src/shipdesk/engine.py:13 | pytest test_gate, test_rollout
- "A name containing "agent" or "bot" is refused." | src/shipdesk/engine.py:144 | pytest test_agent_cannot_approve_new_access; live demo C-106
- "A step is rolled back when errors are over 1 point above the old version's, p95 latency over 1.3 times it, or new restarts over 2." | src/shipdesk/engine.py:52 | pytest test_rollout; live demo C-103 and C-104
- "This happens when its errors exceed 3% and the new version stays within the limits." | src/shipdesk/engine.py:68 | pytest test_rollout C-107; live demo
- "It must use one of the longer words from the log lines, and no run of digits missing from the evidence." | src/shipdesk/llm.py:29 | pytest test_model_reply_must_be_backed_by_logs
- "a session gets 15 requests for an explanation, and the server holds 300 sessions, dropping the least recently used." | src/shipdesk/api.py:12 | read _session and explain
- "Seven prepared changes and their state" | src/shipdesk/data.py:17 | live demo list

## Not run

The Try it steps were done on the live address with a browser; the tests and server were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
