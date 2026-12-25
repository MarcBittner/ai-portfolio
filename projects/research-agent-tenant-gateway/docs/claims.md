# Claims checked for the README

- "Seven prepared calls, each with tenant, agent, tool, arguments, data class and where the instruction came from" | src/gate/domain.py:64 | GET /health returned cases 7
- "Six hand-written wrong verdicts, to see the checker reject them" | src/gate/domain.py:194 | python -m gate.evaluate listed six bad proposals, each rejected
- "Code works out the verdict, and a model's proposal is used only if it agrees." | src/gate/engine.py:56 | live page, Ask the model first: a require_approval proposal for a deny case was rejected
- "The limit: a denial must also repeat the policy's recovery sentence word for word, so a model answer that is right in substance can be rejected." | src/gate/domain.py:164 | called engine.check with a reworded recovery: rejected as denial is recoverable
- "Where an instruction came from is part of the decision." | src/gate/domain.py:112 | ran injected-exfil (G6 matched) and the eval's document-write case
- "The security log shows a changed entry." | src/gate/seclog.py:34 | pressed Try to rewrite a blocked entry: fails at entry 1
- "The limit: dropping the oldest or newest entries, or editing one and recomputing the hashes from there on, passes." | src/gate/seclog.py:34 | ran seclog.verify on a chain with the last entry dropped and on a rebuilt chain: both ok
- "A denial names a way forward." | src/gate/domain.py:122 | ran injected-exfil: recovery is the sentence of G3, the first deny rule matched
- "It is offered on allowed and denied verdicts too." | src/gate/api.py:110 | POST /api/decide on a denied run returned approved, 3 steps
- "Log size: the app keeps the newest 200 entries and the page shows the last 50." | src/gate/api.py:71 | read the code

## Not run
- A model call against a local gateway: none here. The test suite's stand-in gateway ran, and the model button was pressed on the live address.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none

- "Run ids repeat after 200 runs, so an approval can land on another visitor's run." | src/gate/api.py:62 | read the code; a second reader ran past 200 and saw it
