# Claims

- "Plain code decides eligibility, not the model." | src/legalplan/service.py:53 | live eligibility check; pytest 40 passed
- "Some made-up figures are caught." | src/legalplan/service.py:486 | read patterns at line 463; live assistant answer passed the check
- "Some made-up figures are caught." | src/legalplan/service.py:486 | read; pytest
- "The plan changes after payroll says yes." | src/legalplan/service.py:752 | read elect_plan; live accepted election with payroll entry
- "A retry skips finished steps." | src/legalplan/service.py:217 | live outage then retry ended scheduled
- "payroll and attorney calls are tried up to three times." | src/legalplan/service.py:752 | read
- "The default signing secret is in the code, so set `LEGALPLAN_WEBHOOK_SECRET` outside a demo." | src/legalplan/settings.py:56 | read

## Not run

- The Docker image was not built. The commands under Run it were run with SQLite, runserver on port 8131 instead of 8080.

## Pictures

pending
