# Claims

- "Code sets tier, days and owner." | src/secintake/api.py:102 | pytest; live steps 1 and 2.
- "Asking for a low tier is not a signal." | src/secintake/engine.py:34 | probe: "There is an active breach, attackers are inside." got P4; live step 2 stayed P2.
- "A missing backup is shown." | src/secintake/engine.py:80 | live risks listed vendor review.
- "The model note is checked." | src/secintake/engine.py:113 | probe: "REQ-999 first" refused; "Five thousand are late." passed; live draft passed.
- "For up to 20 new requests: a tier from P1 to P4, days to answer, an owner and the matched words" | src/secintake/engine.py:34 | live result box.
- "Eval: 9 hand-written requests, by the same author as the rules." | src/secintake/data.py:35 | engine.evaluate() scored 9 of 9 routing and all tiers.

## Not run

- The `LLM_GATEWAY_URL` route was not run locally. The live demo's model picked a team and drafted a note.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
