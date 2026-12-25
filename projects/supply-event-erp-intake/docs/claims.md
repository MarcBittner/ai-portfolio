# Claims

- "The event id is the transaction key." | src/sei/erp.py:32 | Send event 1 then Send it again on the live demo: one ERP transaction
- "A lost reply is not a new event." | src/sei/erp.py:34 | Lose next ERP reply, Send event: drift shown; Run retry pass: match
- "A held event can be corrected." | src/sei/pipeline.py:47 | Send incomplete event then Fix the location on the live demo; missing id returns 422 (pipeline.py)
- "Order is kept per item and room." | src/sei/pipeline.py:110 | Send seq 3 before seq 2 on the live demo; pytest dead letter test

## Not run

Nothing.

## Pictures

Pending: a script adds them.

## Unsure

Nothing.
