# What backs the README

Each line: the sentence, where the code or test is, what was run.

- "The page opens on parcel-map-prod, stuck in UPDATE_ROLLBACK_FAILED with six red resources." | tests/test_rescue.py:28 | pytest; counted by hand in events.json: Database, TileIndexer, TileExporter failed to roll back, TileExporterAlarm was cancelled, DataStack and TilesStack repeat it: 6
- "The advice: skip 2, repair 1, leave 3 alone." | tests/test_rescue.py:28 | pytest; by hand: downgrade and retired runtime cannot go back (2), missing build can be put back (1), one cancelled and two parents (3)
- "The answer is AWS would refuse it: three of the six may not be skipped." | tests/test_rescue.py:58 | pytest and the same clicks in Chromium at 1360 and 390 px
- "It is blocked on four settings." | tests/test_rescue.py:140 | pytest; by hand from the two templates: EngineVersion, Family, Runtime, Code.S3Key
- "Two more examples: a launch template deleted by hand, which needs two rounds, and a case where nothing should be skipped." | tests/test_rescue.py:88 | pytest and both examples clicked through in Chromium
- "Skipping is the last choice." | src/stackrescue/rules.py:38 | pytest test_message_rules; a version going up and a permission error are not skipped
- "The database engine refuses to go back a version, so the database is skipped." | src/stackrescue/rules.py:39 | pytest test_message_rules with 16.4 to 14.12 and, to break it, 12.3 to 16.4
- "It follows AWS's rules for the skip list." | src/stackrescue/engine.py:165 | pytest: cancelled, nested stack, logical ID for a stack name, already skipped, rollback not tried yet
- "It looks one round ahead." | src/stackrescue/engine.py:190 | pytest test_deleted_launch_template_needs_two_rounds; without templates a warning says it cannot look
- "The rescue ends with the template." | src/stackrescue/reconcile.py:94 | pytest test_patch_clears_the_next_deploy_and_touches_nothing_else; an edit that misses one setting stays blocked
- "It says when it does not know." | src/stackrescue/rules.py:172 | pytest test_unknown_failure_is_never_put_in_the_plan
- "The server keeps nothing." | src/stackrescue/main.py:100 | read the code: no store and no file write; 40 mixed requests, 20 at a time, no mix-up; container stopped and started between two clicks
- "About twenty patterns are covered." | src/stackrescue/rules.py:38 | counted by hand in rules.py: 4 that cannot go back, 8 to repair, 4 temporary or limits, 5 for missing things: 21
- "Output of describe-stack-events, one JSON block per stack, up to 4 MB in one request." | src/stackrescue/main.py:15 | pytest test_bad_input_is_422_and_too_much_is_413; 5 MB pasted in Chromium
- "Other tests cover broken input, hostile text, a stack of 500 resources, and the runbook against a stand-in for the AWS CLI." | tests/test_api.py:58 | pytest; in the container with half a CPU the answer took 1.6 seconds
- "It stops if the stack has moved on or a repair check fails, and starts drift detection at the end." | tests/test_api.py:88 | pytest runs the script with a stand-in for aws: other state, missing build, both fine
