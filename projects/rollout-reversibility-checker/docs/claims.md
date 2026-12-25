# Claims checked for README.md

- "Code recomputes a model's answer." | src/gate/domain.py:125 | stand-in model with a wrong label was rejected and the computed answer shown; pytest test_model_proposal_verified
- "With **Ask the model first**, a model's proposal is accepted only when its labels, blocked steps, reasons and verdict match what code computes." | src/gate/engine.py:57 | same stand-in runs
- "The limit: both rest on the effect and needs declared for each step." | src/gate/domain.py:34 | domain.label of a step titled "Delete all data" with effect binary gave reversible
- "A delete declared as a binary deploy is labelled reversible." | src/gate/domain.py:34 | same call
- "The instructions for the engineer come from code." | src/gate/domain.py:149 | read plan(): it uses the case steps, not the proposal
- "The limit: you choose one of the built-in plans and cannot paste your own." | src/gate/api.py:58 | RunReq takes a case id only
- "A one-way step needs a check before and after it." | src/gate/domain.py:74 | domain.blocked on a format step between two unrelated checks returned {}
- "The limit: any check counts, even one unrelated to that step." | src/gate/domain.py:82 | same call
- "A blocked built-in plan gets a way forward." | src/gate/domain.py:149 | page walk: three no-go plans printed a safe order or asked for a step
- "It prints a safe order, taking ready steps in the order reversible, check, one-way, or asks for a validating step." | src/gate/domain.py:92 | page walk and pytest test_missing_validation_asks_for_a_step
- "The limit: approval is still offered on a no-go plan." | src/gate/api.py:95 | approved the early-switch run; recorded as approved
- "Some malformed replies, such as null content, return HTTP 500." | src/gate/llm.py:33 | stand-in with content null: HTTP 500
- "After 200 runs, new runs reuse one id, so a decision can land on another visitor's run." | src/gate/api.py:64 | 203 runs: the last ids were r201, r201, r201
- "visitors see one audit list, which shows the last 50 entries." | src/gate/api.py:111 | read audit()
- "10 cases written for this repo." | src/gate/evaluate.py:13 | python -m gate.evaluate printed 10/10

## Not run

- The Try it steps on the live address: this session's network refuses the host. All five were run in Chromium against a local server.

## Pictures

pending

## Unsure

none
