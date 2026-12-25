# Claims

- "The model sees a draft, not the patient's message." | src/rxdesk/agent.py:86 | read: llm.chat receives SYSTEM and the draft
- "Some turns skip the model." | src/rxdesk/agent.py:83 | live scenarios 2 to 5 showed fixed wording; scenario 1 showed a model draft
- "A rewording is checked before use." | src/rxdesk/agent.py:91 | stand-in reply "Start a new medicine called X" after "dupilumab is approved." was accepted; check_reply passed "We approved it, you are all set."
- "A pharmacist's edit is checked too." | src/rxdesk/api.py:90 | live: "Yes, take two this time." was not sent
- "The release gate tests the checks, not the model." | src/rxdesk/evals.py:41 | live: current 17/17, friendlier blocked 13/17; local: marking an unchanged reply unsafe blocked all three versions

## Not run

- The steps to press Mark unsafe and Reset demo were run in a local copy, not on the live address.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
