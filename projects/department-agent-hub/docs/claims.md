# Claims

- "Payment, signing and external sends wait for a named role." | src/agenthub/engine.py:102 | live: deposit refused for Raj Mehta, paid after Lena Park approved; pytest requester rule
- "The person who asked for the goal cannot approve its steps." | src/agenthub/engine.py:127 | pytest; read decide()
- "The screen and the agent interface use the same decision code." | src/agenthub/api.py:117 | pytest: approve_task by raj is an error, as on the screen
- "A task is routed to a switched-on model in its own region." | src/agenthub/engine.py:59 | live: china-region off blocked the email
- "An agent reply leaves out other departments' records." | src/agenthub/engine.py:151 | live MCP reply for Mia Torres
- "The audit log is a chain of SHA-256 hashes." | src/agenthub/engine.py:31 | live: Check the chain 27 rows intact, tamper test broke at row 14

## Not run
- Docker image: not built (no image builds on this machine).

## Pictures
pending (added by the program)

## Unsure
none
