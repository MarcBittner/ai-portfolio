# What was run to check the README

App run locally with `uvicorn stackgate.app:app`, steps pressed in Chromium with a script. Tests: `pytest -q`, 27 passed, with Node, so the CDK comparison ran.

The commands under Run it were run as printed in a fresh copy (Python 3.13): the tests passed and the page answered on port 8080.

- "Sample cost per month is $874." | src/stackgate/rules.py:128 | Page opened: 80 + 330 + 249 + 120 + 73 + 22 = 874 in the cost table, tile reads $874
- "The gate says "Passes", every listed control reads "met", and the cost tile falls to $832." | tests/test_gate.py:28 | Pressed Apply all fixes: Passes, 0 and 0, $832, eight rows met. 80 + 498 + 96 + 73 + 22 + 30 + 8 + 25 = 832
- "The answer is "Blocked", with 3 findings." | src/stackgate/rules.py:113 | Pressed Check template: bucket, no trail, no GuardDuty
- "Goes back to the starting stack with its 13 findings" | tests/test_gate.py:20 | 3 + 8 + 2 = 13. Pressed Reset stack: Blocked, 3 and 8, $874
- "It judges the template, not the source code." | src/stackgate/app.py:72 | Posted a YAML template to /api/check: 422. rules.py takes only a parsed template
- "The same template gets the same answer." | src/stackgate/rules.py:3 | Two requests gave the same CSV. rules.py imports only json and re
- "They cover only the 13 listed problems, so a pass is not proof that a real deploy works." | src/stackgate/rules.py:18 | Counted the entries of FIXES: 13
- "An open blocker or control gap fails the build." | src/stackgate/__main__.py:16 | Base template: exit 1. All fixes: exit 0. All but the two cost fixes: passes is true with 2 cost findings
- "The fixes are checked against CDK." | tests/test_gate.py:41 | pytest with Node 22: base, 13 single fixes and the full set compared
- "The evidence points at one exact template." | src/stackgate/app.py:52 | CSV with no fix twice: same hash. CSV with fix gp3: another hash
- "The access rule reads separate policies, not ones written inside a role." | src/stackgate/rules.py:70 | Pasted a role with an inline policy allowing * on *: not flagged. The same statement in an AWS::IAM::Policy: flagged
- "The page runs without Node." | src/stackgate/app.py:28 | Started uvicorn with no Node on the path: the page answered with 200
- "The test that runs CDK is skipped without it, and `infra/synth.py` stops." | tests/test_gate.py:42 | With no Node on the path: 26 passed, 1 skipped, "CDK synthesis needs Node"; `python infra/synth.py` ends in an error
- "To rebuild the templates after a change to the stack, run `python infra/synth.py`, which needs Node." | infra/synth.py:18 | Run with Node 22 on the unchanged stack: exit 0, the templates came out the same

## Not run

- The live address: this session's network refuses it. The same steps were done on a local copy.

## Pictures

Pending: docs/main.webp and docs/after.webp.

## Unsure

Nothing left in the text.
