# Claims

- "Plain code decides eligibility, not the model." | src/legalplan/rules.py:35 | local eligibility check; pytest 31 passed
- "Some made-up figures are caught." | src/legalplan/service.py:463 | read patterns
- "A retry skips finished steps." | src/legalplan/service.py:217 | local outage then retry ended scheduled
- "The model is optional." | src/legalplan/llm.py:22 | local assistant with no gateway shows the rules answer
- "each submit or retry tries the attorney call up to three times." | src/legalplan/service.py:240 | read
- "The default signing secret is in the code, so set `LEGALPLAN_WEBHOOK_SECRET` outside a demo." | src/legalplan/settings.py:56 | read


## Not run

- The Docker image was not built. No live address answers, so Try it was done locally with SQLite, on port 8080.

## Pictures

pending
