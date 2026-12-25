# Claims

- "The model proposes; the rules decide." | src/policy_gate/ledger.py:69 | live page: the injected invoice was blocked by the rules
- "A model's amount is checked against the task." | src/policy_gate/agent.py:53 | fake amount 999 fell back to the stand-in; invoice number 5521 was accepted (the stated limit)
- "A model reading a policy only fills gaps." | src/policy_gate/api.py:199 | fake values not in the text were rejected; a country named in a friendly sentence was accepted (the stated limit)
- "The log is hash-chained." | src/policy_gate/ledger.py:108 | live page: tamper step showed the chain broken at entry 1
- "Eval: the eval command of run.sh runs 19 gate cases, 6 policy readings and 3 log checks." | src/policy_gate/evaluate.py:19 | the eval ran from a copy and passed; 19 cases, 6 readings and 3 checks counted

## Not run

Every Try it step was run on the live address with a headless browser, with the model boxes unticked. The run.sh commands under Run it were run from a copy of the folder, and /health answered.

## Pictures

Pending.

## Unsure

Nothing kept.
