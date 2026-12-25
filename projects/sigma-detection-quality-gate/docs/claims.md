# Claims

- "A rule must raise no alert on five days without an attack." | src/detgate/events.py:53 | live app, office rule before the filter: check fails with 5 alerts on a week with no attack
- "A field the rule reads must appear in today's events." | src/detgate/gate.py:88 | live app, ticking the parser rename: Fields still arriving fails
- "The verdict is \"Blocked: does not ship\": one test case fails and the rule alerts five times on a week with no attack." | src/detgate/gate.py:95 | live app, first view
- "Up to 12 test cases of 30 events each are run." | src/detgate/gate.py:53 | read only
- "a rule of up to 12,000 characters, without YAML aliases." | src/detgate/engine.py:10 | live app, pasting an alias: "Blocked: YAML aliases are not allowed"

## Not run

None of the Try it steps left out. Tests run with PYTHONPATH=src and the shell gate over content/detections on this machine.

## Pictures

Pending.

## Unsure

None.
