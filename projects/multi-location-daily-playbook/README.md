# multi-location-daily-playbook

Every business with many locations already has systems that record what happened yesterday. This one answers what to do tomorrow. For six fictional restaurant locations it forecasts tomorrow's covers, says how many labor hours to cut or add, what to order, and which vendor invoices overcharged you. Then it prices every accepted decision against what really happened, including the ones that cost money.

The model only phrases the morning brief. Code does the forecast, the staffing and order arithmetic and the invoice audit, and it rejects a model reply that uses a number it did not compute or names another location.

**Live:** https://multi-location-daily-playbook.demo.tanglement.ai (all locations, sales, vendors and prices are invented).

## Try this (about three minutes)

1. **How busy will tomorrow be?** Read the table: Ballpark Grill has a home game (+25% on the calendar), Campus Commons Cafe has its last day of classes (-10%). Under it, the backtest: this forecast against "same as last week" over the last 14 days.
2. **Write the brief** for Campus Commons Cafe. The page says which tier wrote it; if the model is busy, a template answers and says so.
3. **Scan without second pass**: six invoice lines raised, four real. **Scan with second pass**: the two look-alikes are dropped with the reason (a signed price schedule that took effect on 1 December, a credit memo that already covers a short delivery).
4. **Accept all**, then **Close the day**. Actual covers arrive and each decision is priced: Campus saves 8 hours; Galleria's cut was a little too deep and shows as a smaller gain; Harbor's added hours cost less than they protected; the four invoice disputes recover $225.80; the day closes at +$897.40.
5. **Run the offline eval** and **Show the audit chain**.

## Why it is built this way

- A manager needs one decision per location, not a dashboard. Each recommendation names the location, the number and what it is worth.
- Past events are divided out of the history before averaging, so one game day does not inflate every Wednesday.
- Invoice rules are loose on purpose and a second pass reads the evidence. A price above the base contract is not an overcharge if an amended schedule says so.
- The ledger is the point: a recommendation that cost money is shown as a loss, because that is how the next one gets better.

## Run locally

```bash
cd projects/multi-location-daily-playbook
./run.sh setup
./run.sh eval        # offline, prints the eval table, exit code is the gate
./run.sh serve       # http://127.0.0.1:8074
./run.sh test
```

Set `LLM_GATEWAY_URL` to the shared gateway for a model-written brief; without it a template is used and the page says so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, no database, 256 MB; state is in memory, one desk per `x-session` header (50 kept).
- **Forecast (`forecast.py`):** mean of the last four same weekdays, each divided by the listed event factor, times a one-week trend clamped to 0.92 to 1.08, times the listed events for the target day. The backtest forecasts each of the last 14 days using only earlier days.
- **Plan (`plan.py`):** needed hours = covers / covers per labor hour for the location; cut or add only outside an 8% band; orders = forecast usage x 1.10 minus on hand, rounded up to case packs.
- **Invoices (`invoices.py`):** scanner rules are price above base contract, billed quantity above received, repeated line. The second pass applies the effective-dated amendment, credit memos and the receiving log. Amounts are integer cents.
- **Ledger (`desk.py`):** realized value uses actual covers. A cut that leaves the shop short is charged at 3x wage per missing hour; added hours are credited for the part that met real demand. That multiplier is an assumption of the demo, not a measurement.
- **Brief (`brief.py`):** numbers and location names in the model's text are checked against the computed facts; a failed check falls back to the template and the label says why.
- **Data:** `data.py` is generated from fixed formulas with a deterministic pseudo-noise term; nothing is random between runs.
