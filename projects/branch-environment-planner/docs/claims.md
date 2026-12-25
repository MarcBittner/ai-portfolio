# Claims

- "Code builds the plan and applies the guardrails." | src/branchenv/plan.py:72 | live: agent sample blocked, raw-data sample blocked; POST /api/create on a blocked body gives 400 (tests/test_fleet_api.py)
- "The word rules hold on to what they spot." | src/branchenv/llm.py:66 | stubbed model reply: "agents need the loan service with real data for 12 hours" gave engineer and 2 hours with raw-clone kept; "an agent wants search for 3 days" kept agent with 2 hours
- "A model note with a new run of the digits 0 to 9 is replaced." | src/branchenv/llm.py:100 | stubbed note "It costs nine hundred dollars." was accepted
- "The delete time is set when an environment is created." | src/branchenv/fleet.py:34 | live: Move the clock 4 hours tore down the agent environment

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
