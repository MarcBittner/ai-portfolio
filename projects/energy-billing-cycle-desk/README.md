# energy-billing-cycle-desk

A monthly billing cycle for a retail-energy company, built the way a customer billing platform has to be: meter reads in, invoices out, and no way to bill a customer twice. It is a Django and Django REST Framework service with the invoice run done as a Celery task.

Five fictional commercial accounts, November meter reads, three plans. Nothing real is read or sent.

- **Invoices from meter reads.** Each invoice has energy lines and a base-fee line per plan the customer was on, in whole cents, rounded half up.
- **Mid-cycle plan change.** Birch Hollow Apartments moved from month-to-month to a fixed plan on 16 November. Its invoice has two energy lines at two rates and a base fee prorated by days.
- **Missing meter reads.** Cedar Point Dental has no reads for 10 to 12 November. The invoice uses the average of the known days for those days and says so.
- **Safe to re-run.** Running the November cycle a second time creates nothing; one invoice per account per period is enforced by the database, not only by the code.
- **Payment events from a processor.** The webhook records each event id once. Sending the same event again is answered as a duplicate and not applied.
- **Closed periods stay closed.** A plan change that would reach into an invoiced period is refused with 409.

**Live:** https://energy-billing-cycle-desk.demo.tanglement.ai

## Try this (about two minutes)

1. **Run November cycle**: five invoices created. Open the Cedar Point invoice (estimated reads flagged) and the Birch Hollow invoice (two plans).
2. **Run it again**: five skipped, none created.
3. **Pay Alder Street $200**, then **send the same event again**: the second is a duplicate and the balance moves once.
4. **Switch Alder Street to FLEX from 20 Nov**: refused, November is invoiced.

## Run locally

```bash
cd projects/energy-billing-cycle-desk
./run.sh setup
./run.sh serve   # http://127.0.0.1:8074
./run.sh test
```

## Technical details

- **Stack:** Python 3.11, Django 5, Django REST Framework, Celery, SQLite, gunicorn; one static page with no build step. One container, `$PORT`, `GET /health`.
- **Billing engine (`ledger/billing.py`):** pure functions, no database. Rates are tenths of a cent per kWh, reads are watt-hours, money is integer cents. The plan in force on a day is the latest assignment starting on or before it; energy is summed and rounded per plan segment, base fee is `monthly * days_on_plan / days_in_period`, both rounded half up with `Decimal`.
- **Estimated reads:** a missing day takes the integer average of the reads that exist in the period; the days are stored on the invoice. A period with no reads, or a start with no plan, fails that account and is listed in the run's `failures` while the other accounts are still billed.
- **Idempotent run (`ledger/tasks.py`):** `run_billing_cycle` skips accounts that already have an invoice for the period, and a unique constraint on (customer, period) backs it up. Each invoice and its lines are written in one transaction. Celery runs eagerly with an in-memory broker in this demo so one container is enough; with a Redis broker and a worker the same task runs unchanged.
- **Webhook:** unique `event_id`; the insert is attempted and `IntegrityError` is the duplicate signal, so two concurrent deliveries cannot both apply.
- **Data:** SQLite file in the container's temp dir, reseeded at start and by `POST /api/reset`. Tables come from `migrate --run-syncdb`; there is no migration history. On a real platform this is PostgreSQL with migrations.
- **Tests:** `tests/test_billing.py` (proration, rounding, estimates, errors), `tests/test_api.py` (idempotent run, duplicate payment, refused switch).
