# Claims behind the README

Numbers not found literally in the code, tests or data:

- 5,400.00 | app/services/payments_desk.rb: reserve 18,400 less 1,000 deductible, less 12,000 paid; read from the running app

Counted in the code: 8 opened and 4 held are asserted in test/intake_test.rb; three tasks are `DIARIES` in app/services/intake.rb.

"Database writes run one at a time": `lock!` in payments_desk.rb adds no row lock on SQLite. The protection is the transaction, which Rails 8.1 opens in immediate mode on SQLite (`internal_begin_transaction(:immediate, nil)` in activerecord 8.1.4.1).

"They keep counting up after a reset": seen on the live address (CLM-00017, then CLM-00026) and on a local copy (CLM-00001, then CLM-00009). `SampleData.load!` tries to restart the count, but `table_exists?("sqlite_sequence")` is always false in Rails.

## Corrected sentences

- "It then refuses a payment that goes past the money set aside, and holds a large one until a second person approves." | app/services/payments_desk.rb:19-24 | on the live address $12,000 with $5,400 left was refused, and $12,000 above a $10,000 limit waited
- "Set **Acting as** to a supervisor" | app/services/sample_data.rb:20-21 | there are two supervisors now; either one could approve the adjuster's request
- "a line when the claim opens, a task is done, or a payment is asked for, approved or refused" | app/services/intake.rb:42, app/services/payments_desk.rb:28 and 46, app/controllers/claims_controller.rb:8, app/controllers/payments_controller.rb:37 | read the history on the live address after one request, two refused approvals, one approval and one refused payment: a line for each
- "A report that fails a check is held." | app/services/intake.rb | 4 of the 12 sample reports are held, each with its reason
- "The cause itself is a keyword match, and one keyword wins" | app/services/loss_report_reader.rb:41 | sent the hail and rain water report to the live address; it opened as water
- "The limit is the lower of two: that of the claim's adjuster and that of whoever is paying." | app/services/payments_desk.rb:23 | a supervisor with a $100,000 limit asked for $12,000 on a claim whose adjuster has $10,000; it waited, the same supervisor could not approve it, and a second one could
- "Each payment is checked alone, so two smaller ones are not added up." | app/services/payments_desk.rb:24 | $9,000 and then $8,000 on the same claim, by an adjuster with a $10,000 limit, were both issued at once

## Not run

Every Try it step was done on the live address. Every command under Run it was run (the server on another port), and so was Brakeman, with Ruby 3.3.14 and Node 20 (not Node 22).

- Two payment requests at the same moment were not run. The claim rests on the Rails and payment code named above.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 1, after.webp after step 5.

## Unsure

Nothing.
