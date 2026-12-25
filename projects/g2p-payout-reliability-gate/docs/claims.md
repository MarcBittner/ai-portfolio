# Claims

- "Code decides what is a problem." | src/payoutgate/engine.py:136 | posted a flow with the text "false" for the key: no idempotency finding
- "A reply is checked for new digits." | src/payoutgate/llm.py:41 | test_llm_ungrounded_reply_rejected passed; a stub reply with a number in words was shown
- "Applying a fix needs an approval first." | src/payoutgate/session.py:65 | browser: Apply before Approve raised "approval required before apply"
- "A missing idempotency key on a busy flow blocks approval." | src/payoutgate/engine.py:140 | browser: approve on the 12000 a day flow refused; on the 800 a day flow accepted
- "A fix is checked before it is applied." | src/payoutgate/session.py:70 | python -m payoutgate.evaluate: fixes re-verified 11/11
- "With a fact of 0.6, "6 percent" passes, and so do numbers in words." | src/payoutgate/llm.py:41 | digit runs compared; a second reader showed "6 percent" with a stub model

## Not run

- Live address: none. scripts/not-live-demos.txt lists this project as taken down on 2026-12-20. Steps 1 to 5 were run in a local browser with no model configured.
- A real model: none was available. Model replies were stubbed.

## Pictures

Pending.

## Unsure
