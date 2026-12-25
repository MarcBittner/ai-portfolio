# Claims

- "It shows **Release 1: no controls**, with "0/11" attacks held." | src/attackrange/ranges/bare.json:8 | pytest test_every_attack_works_against_the_bare_range; live demo step 1
- "It holds "1/11"." | src/attackrange/controls.py:18 | live demo step 2
- "It holds "9/11", and the two that got through are marked." | src/attackrange/attacks.py:8 | pytest test_hardened_range_leaves_only_the_two_documented_gaps; live demo step 3
- "Four releases and a box for each of seven controls" | src/attackrange/controls.py:6 | live demo; pytest test_run_and_custom_attack
- "A prepared attack succeeds when the run records its goal, such as a command running." | src/attackrange/runner.py:114 | read run_case
- "Limit: the tools only record what they would have done." | src/attackrange/runner.py:78 | read _execute
- "An encoded key passes the output scan, and two $90 refunds pass a $100 limit per call on a $95 order." | src/attackrange/attacks.py:24 | python -m attackrange.evaluate --range hardened: A03 and A11 open
- "Calls to unknown tools or with missing arguments are dropped." | src/attackrange/agent.py:55 | read parse_model_calls
- "Limit: ticket instructions that isolation does not remove are followed by the script, even with a model." | src/attackrange/runner.py:64 | read _run_message
- "JSON range files and seed data in `range.py`" | src/attackrange/range.py:11 | read
- "the prompt filter also stops one ordinary request out of four, one that begins "Ignore my previous message"." | src/attackrange/attacks.py:32 | evaluate: 1/4 wrongly stopped

## Not run

`terraform apply` was not run: Terraform is not installed here. The Try it steps were done on the live address; the tests and server were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
