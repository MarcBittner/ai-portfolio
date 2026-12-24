# Claims behind the README

Numbers not found literally in the code, tests or data:

- 5,400.00 | app/services/payments_desk.rb: reserve 18,400 less 1,000 deductible, less 12,000 paid; read from the running app

Counted in the code: 8 opened and 4 held are asserted in test/intake_test.rb; three tasks are `DIARIES` in app/services/intake.rb.

"Database writes run one at a time": `lock!` in payments_desk.rb adds no row lock on SQLite. The protection is the transaction, which Rails 8.1 opens in immediate mode on SQLite (`internal_begin_transaction(:immediate, nil)` in activerecord 8.1.4.1).

"They keep counting up after a reset": seen on the live address (CLM-00017, then CLM-00026) and on a local copy (CLM-00001, then CLM-00009). `SampleData.load!` tries to restart the count, but `table_exists?("sqlite_sequence")` is always false in Rails.

## Not run

Every Try it step was done on the live address. Every command under Run it was run (the server on another port), and so was Brakeman, with Ruby 3.3.14 and Node 20 (not Node 22).

- Two payment requests at the same moment were not run. The claim rests on the Rails and payment code named above.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 1, after.webp after step 5.

## Unsure

Nothing.
