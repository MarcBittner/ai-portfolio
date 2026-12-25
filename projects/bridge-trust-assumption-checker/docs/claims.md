# Claims

- "A proposal is only five numbers and settings." | src/btrust/domain.py:108 | Read parse() and KEYS.
- "Signatures, confirmations, replay protection, hourly cap and upgrade delay are read from it, and code judges them." | src/btrust/domain.py:127 | Live rule planner and risky change showed each check.
- "A setting may not get weaker." | src/btrust/domain.py:127 | Live risky change: three "is not" rules failed.
- "The limit: where there is no cap yet, adding one of any size passes this rule, and the next one has to catch it." | src/btrust/domain.py:129 | Live risky change on the first case: cap 0 to 1,000,000,000 passed the rule and failed the 25% assumption.
- "The result must also pass the assumptions." | src/btrust/domain.py:142 | evaluate: guard 7/7.
- "Confirmations are twice the deepest reorg or more, replay is bound to nonce and chain id, the daily outflow is at most 25% and the delay at least 48 hours." | src/btrust/domain.py:66 | evaluate: analysis 12/12.
- "The limit: confirmations and delay have no upper bound, so a proposal that would stall the bridge passes." | src/btrust/domain.py:66 | judge() with confirmations 1000000000 and delay_h 1000000 returned passed.
- "A blocked proposal cannot be approved." | src/btrust/api.py:91 | Live: Approve on the risky change was refused.
- "It runs without a model." | src/btrust/kit.py:83 | pytest; evaluate.
- "The limit: its proposal can be blocked too, for example with three validators of which one operator runs two." | src/btrust/domain.py:56 | propose(n=3, max_share=2, use_model False): blocked, "3 of 3 signatures".

## Not run

- "Ask the model" on the live page: not pressed.
- uvicorn command: the app was driven by tests, functions and the live page.

## Pictures

- Pending.

## Unsure

- Nothing.
