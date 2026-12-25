# Claims in the README of noc-backup-ticket-desk

- "Press **Reset sample data**. The queue shows six tickets, three of them P1." | src/nocdesk/data.py:20 | walked on the live address with a headless browser, 2026-12-24: 6 open tickets, 3 open P1
- "Age of the newest good copy drives priority." | src/nocdesk/rules.py:79 | walked on the live address with a headless browser, 2026-12-24: queue order; read the branch
- "Closing needs the work recorded." | src/nocdesk/desk.py:106 | walked on the live address with a headless browser, 2026-12-24: refused with the four missing items, closed after they were done
- "The text is templates." | src/nocdesk/rules.py:126 | read rules.py: no model call
- "A successful job can still open a ticket." | src/nocdesk/rules.py:45 | walked on the live address with a headless browser, 2026-12-24: the case management job with a successful run is in the queue

## Not run

- The Run it block was run on a copy, with the virtualenv made by uv because this machine lacks the venv module.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
