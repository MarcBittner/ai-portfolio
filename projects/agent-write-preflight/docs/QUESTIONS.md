# Five questions a platform owner may ask

**1. Do our mandatory fields not hold for the API as well?**
Those that live on the server do: data policies, access rules, and "before" rules that stop the write. UI policies and client
scripts belong to the form, and the API does not run them. The report says for each field where the rule is held. A field marked
mandatory in the dictionary counts as held, with the note "confirm on your instance". Client scripts are not read at all.
See `compare_form` and `server_side` in `src/preflight/report.py`.

**2. Can we trust that the list of side effects is complete?**
Only for the scripts it could read. Everything else stands under "could not read", above the rest. The sandbox runs the same
scripts, and `tests/test_property.py` fails if something happens that is on neither list. Limits: rules that are not in your export are not seen, the sandbox is a stand-in
written for this project, and the kinds of rule under "ignores" are on neither list, except flows found in the export.
See `src/preflight/walk.py` and `src/preflight/sandbox.py`.

**3. If we add the data policies, do we still need the gate?**
Add them first. They are the better fix, and the report writes the list. The gate is for what they cannot say: how many records
one call may touch, when a person must agree, and that the agreement ends when the numbers change.
See `src/preflight/gate.py` and `tests/test_gate.py`.

**4. How much is left to the model?**
Which tool to call, and with which values. It does not decide what is allowed, and no tool lets it approve. After a refusal it
reads which field is missing and what is allowed, and tries again. If a person has to act, it stops.
See `src/preflight/agents.py`.

**5. What would you do in the first two weeks here?**
Export the rules around two tables and run the check. Go through the "could not read" list with you. Add the data policies. Then
connect one tool behind the gate on the development instance and compare its predictions with what you see there. What the tool
ignores has to be read by hand, flows first. The commands are in the README, the code in `src/preflight/cli.py`.
