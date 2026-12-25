# Claims

- "Patterns over the added and removed lines look for six kinds of flaw." | src/agent_gate/gate.py:12 | pytest test_each_blocker_names_its_rule
- "A finding blocks; a clean change whose path starts with a sensitive folder goes to a code owner." | src/agent_gate/gate.py:69 | live demo steps 1 to 3; python -m agent_gate.evaluate
- "Limit: a flaw the patterns do not describe is not found." | src/agent_gate/gate.py:24 | decide() on a route with {id}: MERGE
- "Its concern moves "May merge" to "Code owner" in the review result and changes nothing else." | src/agent_gate/review.py:45 | pytest test_model_only_tightens
- "After each step the code tests that it took effect." | src/agent_gate/phases.py:54 | live demo step 4: three steps held
- "The agents drop to "Suggest only", two queued changes are pulled and three credentials are marked revoked." | src/agent_gate/phases.py:32 | live demo step 4
- "Ten prepared changes, each with its verdict" | src/agent_gate/cases.py:34 | live demo evaluation: 10 rows

## Not run

None. The Try it steps were done on the live address with a browser; the commands were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
