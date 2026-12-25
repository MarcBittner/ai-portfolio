# Claims

- "Field names and operators come from fixed lists." | src/detlab/rules.py:21 | read validate() and compile_sql(); tests pass
- "A draft that finds no planted incident on the first day, or raises over 25 alerts, is replaced by a template." | src/detlab/draft.py:122 | read draft() smoke test
- "A filter or grouping on the answer key is refused." | src/detlab/rules.py:12 | eval guards 5 of 5; live page lists the sample rules
- "Only the digits are compared, not their units, so a wrong sentence can pass." | src/detlab/triage.py:62 | read verify()
- "Anyone using the page can give it, and a trial only records." | src/detlab/api.py:110 | read decide(): no sign-in
- "The response steps are text, and nothing is blocked." | src/detlab/triage.py:11 | read PLAYBOOKS; no call acts on them
- "Precision is 0.385, with 8 ordinary look-alikes among the alerts." | src/detlab/rules.py:130 | live Backtest
- "It requires 20 distinct accounts, and precision on a second day goes from 0.429 to 0.75." | src/detlab/tune.py:30 | live Tune
- "It raises 350 alerts and is switched off." | src/detlab/engine.py:100 | live page: kill switch
- "Data: about 4,800 events a day, built from a seed, with attacks on six threats planted among ordinary look-alikes." | src/detlab/telemetry.py:220 | live page intro
- "Eval: with templates, mean precision goes from 0.442 to 0.983 and recall stays 0.947." | src/detlab/evaluate.py:23 | python -m detlab.evaluate: gate PASS
- "The six threats, with second-day scores after a trial run" | src/detlab/engine.py:25 | live Coverage tab

## Not run

The Docker build of the old README is not printed. The five Try it steps were run on the live address with Chromium; tests (26 passed) and the eval ran here.

## Pictures

Pending.

## Unsure

Nothing.
