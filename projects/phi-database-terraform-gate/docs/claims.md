# Claims

- "Nothing is applied to any cloud." | src/phigate/api.py:88 | read all routes; approve only records
- "A model's fix passes the same check as code." | src/phigate/model.py:54 | read propose(); tests
- "It may only set listed attributes." | src/phigate/rules.py:157 | test_fix_cannot_invent_resources_or_widen_access
- "A blocked plan is refused approval." | src/phigate/api.py:91 | tests; POST /api/approve on the public plan
- "There is no login, nothing ties the approval to a real apply, and an empty list of changes is approved when a name is given." | src/phigate/api.py:88 | approved an empty resource list
- "The model's note is screened." | src/phigate/model.py:60 | test_note_checks
- "Destroying a database has no drafted fix." | src/phigate/rules.py:84 | fix on the rename plan returned 409
- "That problem stays listed for a person, and the plan cannot be approved while it is open." | src/phigate/api.py:62 | live page
- "No rule looks at cluster style database resources." | src/phigate/rules.py:76 | deleting a cluster resource passed
- "A replaced firewall rule is skipped, even one that opens the database." | src/phigate/rules.py:86 | read the delete condition; second reader sent a replaced open rule and it passed
- "They match the exact open ranges for all addresses, so two half ranges pass." | src/phigate/rules.py:14 | two half ranges passed
- "Runs 13 labelled cases beside a "block any delete" rule" | src/phigate/evaluate.py:17 | evaluate run printed 13/13
- "an address setting that is missing from the plan passes." | src/phigate/rules.py:87 | publicly_accessible null passed
- "a plan over 100,000 characters once parsed is refused" | src/phigate/api.py:28 | read _checked

## Not run

- The model path was not run: no gateway locally, and the model buttons were not pressed on the live address.

## Pictures

- Pending, added later by script.

## Unsure

- None.
