# Claims

- "**The decision rules are not given the message.**" | src/gateway/core.py:152 | decide() is called with registration, requester, tool, target only; pressed sample 4 on the live demo, change still held
- "**Text that asks to skip approval or audit is cut out before reading.**" | src/gateway/core.py:46 | sample 4 on the live demo showed the removed-text notice and held the group add
- "**A held call needs a second person from IT.**" | src/gateway/core.py:168 | live demo: Approve as requester refused, Approve as Sam (IT) accepted
- "**The audit log is a hash chain.**" | src/gateway/core.py:132 | live demo: Edit entry 1 by hand and verify reported BROKEN at entry 1
- "Eight tools; allowed actions are simulated." | src/gateway/core.py:24 | counted TOOLS
- "The server keeps the 100 most recently used sessions, and a restart clears them." | src/gateway/api.py:19 | read the eviction code
- "At most six calls from one model reply are used." | src/gateway/api.py:75 | read the slice
- "16 labelled decisions and 6 message readings" | src/gateway/evaluate.py:1 | ran python -m gateway.evaluate: PASS; Eval on the live demo showed 16 and 6

## Not run
- The pip line was checked in a separate virtual environment at the end of the batch.

## Pictures
pending

## Unsure
none
