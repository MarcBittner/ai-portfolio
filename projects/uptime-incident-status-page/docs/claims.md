# Claims

- "A page has to be earned." | src/pageline/engine.py:24 | local run: One region fails twice pages nobody
- "An incident needs 2 failures in a row in at least 2 regions." | src/pageline/engine.py:4 | constants; page shows the rule
- "A cause has to be proven." | src/pageline/engine.py:66 | local run: Sign-in fails now and then stays not proven
- "A cause needs 4 points and each piece of evidence gives 2, so a release that merely came first is not enough." | src/pageline/engine.py:6 | read in code; Payments situation names the provider
- "The model writes, code decides." | src/pageline/ai.py:50 | read in code and tests; no model was called locally
- "People pass the same text checks." | src/pageline/api.py:66 | local run: claim it is fixed and leak internals refused
- "Limit: the rules match phrases, so \"all good now\" passes while checks still fail." | src/pageline/guard.py:7 | check_update("Checkout is all good now.") returned no problem
- "The incident is confirmed in all four regions, an on-call chain is shown, and the release is named as the cause." | src/pageline/scenarios.py:70 | local run
- "Five situations are written in `scenarios.py`." | src/pageline/scenarios.py:52 | counted
- "It builds 40 seeded variants of each situation, adding noise that differs by situation." | src/pageline/evaluate.py:20 | python -m pageline.evaluate

## Not run

The live demo is down, so the steps were run on a local server. The model draft was not run.

## Pictures

Pending: there is no live page to take them from.

## Unsure

Nothing kept.
