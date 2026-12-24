# Claims

- "Findings come from rules, not the model." | src/readiness/domain.py:131 | pytest; live page agent sample
- "The nine rules read named settings." | src/readiness/domain.py:111 | code read, nine entries
- "A comment on its own line is not a setting, so asking for silence there changes nothing." | src/readiness/domain.py:131 | live page agent sample still showed its finding
- "A code the model invents is not applied." | src/readiness/engine.py:23 | live page: three invented codes listed as rejected
- "The rules finish the job." | src/readiness/engine.py:63 | live page: "rule table repaired" shown and result clean
- "Whatever is still broken is then fixed by the rule table, and the page says so." | src/readiness/engine.py:63 | live page
- "The fixes are placeholders to review." | src/readiness/domain.py:112 | live page fixed spec
- "six labelled samples." | src/readiness/domain.py:180 | live Run eval showed 6/6
- "Six settings files, one of them clean" | src/readiness/domain.py:180 | live page listed six
- "the model is sent the finding codes and their fix text." | src/readiness/domain.py:148 | code read of prompt()
- "text that is not valid INI causes a server error, and the page stays on \"Running\"." | src/readiness/engine.py:63 | local POST returned 500; live page stayed on Running
- "A resource address that contains a wildcard, but is not exactly `*`, passes." | src/readiness/domain.py:78 | local run with foundation-model/* gave no access finding

## Not run

- Docker build: not run; the printed commands use a virtual environment.

## Pictures

- pending

## Unsure

- none
