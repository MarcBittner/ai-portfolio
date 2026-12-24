# The sample app and its planted faults

`sample/grooming-app/` is an invented booking app for dog grooming salons. A salon is the customer. Its rows must stay apart from the rows of every other salon. The tests assert that the review finds exactly these six faults.

| # | Where | Fault |
|---|---|---|
| 1 | table `pet_photos` | Row level security was never turned on. |
| 2 | table `customers` | The read policy is `using (true)` for every signed-in user. |
| 3 | view `invoice_totals` | It runs with its owner's rights, so the policies of `invoices` do not apply. |
| 4 | table `reminders` | The insert check asks only for a signed-in user, not for the right salon. |
| 5 | `app/api/invoices/[id]/route.ts` | Selects by the id from the address and never compares the salon. |
| 6 | function `search_customers(q)` | `security definer`, so it searches the customers of every salon. |

## Decoys that must stay quiet

- `service_areas` has no path to a salon and everyone may read it. The tool asks whether it is shared. It does not report it.
- `app/api/payments/[id]/route.ts` takes an id from the address and filters by salon in the joined table.
- `app/api/appointments/[id]/route.ts` selects by id only, then compares the row with the session's salon. The query is listed as not checked, with the line that compares.

## What nothing reaches

- `app/(old)/dashboard-v1/`: no page or route imports it.
- Packages `axios`, `framer-motion`, `lodash` and `recharts`.
- Exports `addTax` and `weekOf`.
- Table `audit_events`: no code, view, function or policy of another table names it.

## The other two samples

- `sample/grooming-app-fixed/` holds only the five repaired files. They are laid over the sample app.
- `sample/hanging-schema/` has a check constraint that calls a function which calls itself three times per step, so inserting a voucher does not end in any useful time. Its `customers` table has no row level security.
