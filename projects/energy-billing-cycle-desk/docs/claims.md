# Claims

App: started with `./run.sh serve` on a local port and driven in Chromium. API calls with curl.

- "A second billing run does not create a second invoice." | src/cycle_desk/ledger/tasks.py:21, src/cycle_desk/ledger/models.py:50 | pressed 1 Run November cycle then 2 Run it again: 5 created, then 0 created and 5 skipped. Break: six runs sent at the same moment under gunicorn with 4 threads left 5 invoices; the log shows IntegrityError on one_invoice_per_period
- "Limit: if two runs start at the same moment, the database stops the double, but one or both requests can end in a server error." | src/cycle_desk/ledger/views.py:36 | same six parallel runs: status 500 for the losers, 5 invoices in GET /api/invoices
- "A repeated payment event is not applied twice." | src/cycle_desk/ledger/models.py:65, src/cycle_desk/ledger/views.py:52 | six parallel posts of event x1: one applied, five answered duplicate; x1 again with another amount: duplicate
- "The same payment sent under a new id is applied again." | src/cycle_desk/ledger/views.py:51 | event x2 with the same account and amount: applied, paid went from 500 to 1000 cents
- "An invoiced month is closed to plan changes." | src/cycle_desk/ledger/views.py:68 | after the run, switches from 15 October, 20 November and 30 November were refused with 409; from 1 December accepted
- "Limit: before the invoice exists, the same switch is accepted." | src/cycle_desk/ledger/views.py:71 | on a fresh database the 20 November switch answered 200
- "Missing meter reads are estimated, and the invoice says so." | src/cycle_desk/ledger/billing.py:49, src/cycle_desk/static/index.html:37 | opened the invoice of account 1003: estimated reads 2026-11-10, 11 and 12
- "Limit: with no reads in the whole month there is no invoice, and the account is listed as failed." | src/cycle_desk/ledger/tasks.py:28 | ran period 2026-12: 0 created, five failures "no meter reads in the period"
- "Then press it on account 1002: two energy lines at two rates, and a base fee for 15 of 30 days." | src/cycle_desk/ledger/billing.py:85 | opened the invoice: Nov 1-15 at 14.2c, Nov 16-30 at 11.9c, base fee 15 of 30 days
- "The reload at start fails while invoices exist." | src/cycle_desk/ledger/seed.py:25, src/cycle_desk/ledger/models.py:45 | ran ./run.sh serve twice on one database file with invoices: the second start stops with ProtectedError
- "Reset demo data works only until the first invoice exists." | src/cycle_desk/ledger/seed.py:25 | POST /api/reset: 200 with no invoices, 500 after a run
- "After two runs collide, later run requests can also fail until the app restarts." | src/cycle_desk/ledger/views.py:36 | after the six parallel runs, four single runs in a row answered 500: "Never call result.get() within a task" (Celery 5.7.0)
- "12 tests cover proration, rounding, estimates, the second run, the duplicate payment and the refused switch." | tests/test_api.py:26, tests/test_billing.py:16 | ./run.sh test: 12 passed

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- The container image: not built. Local Python was 3.13, the container uses 3.11.
- `tests/walk.py`: not run as a file, since Playwright for Python is not installed here. The same steps were done with Playwright for Node.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

Nothing left in the README.
