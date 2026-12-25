# Claims

- "Code decides, the model only narrates." | src/twocloud/rules.py:1 | live demo: findings and files came with and without notes; the explain endpoint returns text only
- "Reading the request, the nine platform rules, the generated files and the change gate are plain tested functions." | src/twocloud/rules.py:77 | pytest -q: 25 passed
- "A note with new digits is thrown away." | src/twocloud/llm.py:47 | grounded("It has ninety nine problems.", "x 6") is True, which is the stated limit
- "Each run of digits in the reply must appear in the facts sent to the model." | src/twocloud/llm.py:43 | tests/test_llm.py
- "Permissions come from what the service uses." | src/twocloud/generate.py:20 | live demo, permissions list after the messy sample
- "A request worded as admin role or admin access is reported, and the role list is built without reading that wish." | src/twocloud/generate.py:21 | GP-002 shown on the live demo; roles() does not read broad_role
- "One request drives both clouds." | src/twocloud/generate.py:175 | pack of the messy sample: dead letters and retention in both modules after the fixes
- "It works with no model." | src/twocloud/llm.py:86 | run with no gateway: tests pass, templates shown
- "All services, teams and requests are invented. Nothing is ever provisioned." | src/twocloud/session.py:80 | live demo provision: "no cloud call was made"
- "Limit: the reading matches words, so \"We do not use a database\" counts as a database." | src/twocloud/intake.py:61 | extract() of that sentence gives database True

## Not run

Nothing: the Try it steps were walked on the live demo, the commands in a new virtual environment.

## Pictures

The two pictures already in docs, kept.

## Unsure

Nothing kept.
