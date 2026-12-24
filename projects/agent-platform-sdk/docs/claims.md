# Claims

- "Code decides actions and doses." | src/agentsdk/support_agent.py:84 | live refund and clinical samples with the model off
- "Reworded replies are checked." | src/agentsdk/runtime.py:134 | tests/test_sdk.py wording check
- "Side effect and dose patterns beat the model." | src/agentsdk/support_agent.py:72 | python -m agentsdk.evals, routing and handoff classes
- "With guards on, a repeated refund call is not paid again." | src/agentsdk/tools.py:70 | live: pressed Run twice, duplicate
- "The agent cannot sign off its own advice." | src/agentsdk/clinical.py:100 | live: Try to approve as the agent, denied
- "Evals and the regression gate" | src/agentsdk/evals.py:80 | python -m agentsdk.evals: 44 of 44
- "44 labelled cases, graded by code, with a gate on its classes" | src/agentsdk/cases.py:1 | ran the evals
- "Turns one of six sample cases into a test case for your session" | src/agentsdk/learning.py:45 | read TRACES
- "The automatic refund limit is £30 a call." | src/agentsdk/support_tools.py:7 | live refund over the limit sample; the cap is 3000 pence
- "up to 200 sessions are kept" | src/agentsdk/api.py:81 | read the code

## Not run
- Docker image build not run. The live model was not used.

## Pictures
- pending

## Unsure
- none
