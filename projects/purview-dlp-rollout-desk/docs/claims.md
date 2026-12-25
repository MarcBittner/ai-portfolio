# Claims

- "Under **Replay of the audit events**, precision is 26% and "Promote to Policy tip" is greyed out." | src/dlprollout/engine.py:65 | live: 26%
- "Two exceptions are ticked, **Minimum matches** becomes 2 and precision rises to 92%." | src/dlprollout/engine.py:91 | live and POST /api/suggest
- "Nine channels, which have a policy, and a suggested order of work" | src/dlprollout/engine.py:112 | live: 5/9
- "The gate is computed by rules." | src/dlprollout/engine.py:65 | live
- "The limit: the stage is kept in the browser, and the server does not record or refuse a promotion." | src/dlprollout/api.py:71 | read of routes and static script
- "With no gateway, or an HTTP error from it, a template is shown and labelled." | src/dlprollout/coach.py:28 | read of coach()
- "Data: 14 days of events from a fixed seed, for five policies." | src/dlprollout/data.py:5 | read of the code
- "Gate levels: precision of 50%, 80% and 95% for the three steps up." | src/dlprollout/engine.py:9 | live checks

- "A message that fails simple text checks, such as one on length, is replaced by a template." | src/dlprollout/coach.py:28 | read of valid()

## Not run

- none of the Try it steps; all run on the live address

## Pictures

- pending

## Unsure

- none
