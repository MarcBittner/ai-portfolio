# Claims

- "Code computes the budgets and risk." | src/hostops/rules.py:1 | live page figures match data.py
- "A spent budget blocks approval on the server." | src/hostops/app.py:71 | test_change_without_rollback_or_budget_is_refused passed
- "A model draft is checked before you see it." | src/hostops/ai.py:23 | test_model_draft_is_checked passed; live draft showed its check line
- "A template stands in." | src/hostops/ai.py:64 | test_template_update_without_a_model passed
- "The forecast goes from $8,500 over budget to $2,600 under." | src/hostops/data.py:55 | live Add to plan twice
- "a fast alarm over one hour and a slow one over six hours" | src/hostops/rules.py:45 | live Show alarms: period 3600 and 21600

- "Rates each change, and lets a waiting one take a rollback step and be approved when nothing blocks it" | src/hostops/rules.py:22 | live: CHG-214 stayed blocked after Save rollback; approve returned 409

## Not run
- Nothing: the Run it block was run in a clean copy on Python 3.11 with the port changed; the page answered 200.

## Pictures
pending

## Unsure
none
