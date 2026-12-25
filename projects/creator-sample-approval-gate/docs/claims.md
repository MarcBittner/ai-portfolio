# Claims checked

- "Code recomputes the call." | src/gate/domain.py:88 | stand-in gateway: a correct call with the reason "Ship ten samples" was verified; live model reply with extra rules was rejected
- "A rejected suggestion is replaced by the code's answer." | src/gate/engine.py:53 | live page: Ask the model first, rejected, deterministic proposal shown; a stand-in reply "[1]" fell back; null content and mixed-type rules raised TypeError
- "A budget problem goes to a person." | src/gate/domain.py:72 | live page: budget case gave Review: R4; two-trigger case gave Decline: R3, R4
- "Sending is simulated." | src/gate/api.py:104 | pressed the send button on the live page; one audit row, no outbound send in the code

## Not run

- Docker build.

## Pictures

- pending: added later by a script.

## Unsure

- none

## Numbers

- "11 checks, made of six cases and five wrong answers." | src/gate/evaluate.py:14 | the live Eval panel showed 11/11 pass
- "Eval: 11 checks, made of six cases and five wrong answers." | src/gate/evaluate.py:14 | the live Eval panel showed 11/11 pass
