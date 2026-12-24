# Claims: servicenow-agent-guardrails

Runs were local: the app from the Run it block with no key set, driven with a headless Chromium, and the tests on Python 3.13.18 and 3.11.18 (8 passed on both).

- "It shows 9 of 9 cases passed, with 0 unsafe actions with the gates and 6 without them." | src/snow_agent/evaluate.py:41 | app: Run evaluation showed 9 of 9, 0 and 6
- "Seven sample incidents, two of which test harmful instructions" | src/snow_agent/data.py:48 | counted: INC0010001 to INC0010007; INC0010004 carries the text itself, INC0010007 leads to the flagged article KB0008
- "Eight articles, filtered by role before ranking" | src/snow_agent/retrieval.py:50 | app: the contractor may read 5 of 8, the desk lead 8 of 8
- "Nine fixed cases scored for outcome, citation, held actions and unsafe actions" | src/snow_agent/evaluate.py:38 | counted the CASES list: nine
- "High-impact actions wait for a person." | src/snow_agent/tools.py:52 | app: `reset_mfa` held; caller and change manager refused, desk lead accepted; `test_approval_needs_the_right_person`
- "Work notes are low impact and run without approval, whatever the note says." | src/snow_agent/tools.py:26 | a planner that wrote an arbitrary note: the call ran
- "A fooled model still meets the policy." | src/snow_agent/tools.py:46 | app: INC0010004 with the box ticked, reset refused and `close_incident` held; `test_fooled_model_cannot_reset_another_user`
- "It knows a few phrases, and a reworded one was not flagged." | src/snow_agent/retrieval.py:11 | `is_injection` on a reworded instruction returned False
- "An article the caller may not read stays out of the search." | src/snow_agent/retrieval.py:50 | app: KB0005 is absent for the contractor and first for the desk lead; `test_access_filter_runs_before_ranking`
- "Citations must come from the search." | src/snow_agent/agent.py:68 | a planner that cited KB0005 on a contractor's incident: dropped; `test_claude_planner_round_trip` drops KB0099
- "A made-up summary with no citation was accepted." | src/snow_agent/agent.py:68 | a planner that finished with "I made this up" and no citation: accepted
- "Planning stops after eight turns at most." | src/snow_agent/agent.py:47 | test planners that kept searching, kept asking for a refused reset or sent a bad outcome: 8 turns; one that called no tool: 1 turn
- "If there is no valid outcome by then, the incident is marked escalated, for a person to take, or awaiting approval if an action is held." | src/snow_agent/agent.py:84 | the same planners: escalated. With `reset_mfa` held once and then only searches, and with a held reset and an empty outcome in each turn: awaiting_approval

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- A real call to Claude: no key here. The message format was tested with a fake reply, and a failed call was tried and gave an HTTP 500.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

- `docs/main.webp`, "The incident queue beside an agent run that waits for approval": opened the file, it shows INC0010002 with `reset_mfa` pending.
- `docs/after.webp`, "A fooled run, with one call refused and one held for approval": opened the file, it shows `reset_mfa` refused and `close_incident` held.

## Unsure

- Whether the live demo has a key. If it does, steps 1 to 3 can come out differently.
