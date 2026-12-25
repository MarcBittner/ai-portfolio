# Claims

- "Rules pick the cause." | src/orbitslo/investigate.py:53 | tests/test_core.py stubs a disagreeing model: the action stays from the rules; api.py passes the rules cause to the gate
- "A model's citations are checked." | src/orbitslo/investigate.py:39 | tests with id E99 are rejected; live, a reply citing nothing showed as rejected
- "Figures in the model's summary are looked up." | src/orbitslo/record.py:64 | tests stub a summary with 987654: replaced
- "A fix runs after the gate allows it and an approver is sent." | src/orbitslo/api.py:86 | TestClient sent two spaces as approver for every action on five incidents: allowed ones ran, others were blocked
- "A changed audit entry shows up." | src/orbitslo/record.py:36 | tests/test_core.py edits an entry and verify() is false
- "Five seeded incidents, including a harmless two-minute spike" | src/orbitslo/sim.py:58 | counted SPECS; short-blip blocks every action
- "Five actions that pass through a gate before they run" | src/orbitslo/gate.py:8 | counted ACTIONS
- "Runs the rules and gate over 40 variants" | src/orbitslo/evaluate.py:12 | ran python -m orbitslo.evaluate: 8 seeds for each of 5 classes, PASS
- "Press Move radar-site-2 to its backup link." | src/orbitslo/gate.py:13 | pressed on the live address: blocked

## Not run

- none of the Try it steps; all were run on the live address with a headless browser

## Pictures

- pending

## Unsure

- none
